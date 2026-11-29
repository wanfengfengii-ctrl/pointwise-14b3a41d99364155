import argparse
import json
from pathlib import Path

from closeout.desk import handle_receipt_return, handle_report_lookup, handle_seal_request, render_closeout_page
from closeout.intake import initialize_intake_schema
from closeout.report import initialize_report_schema
from issue.desk import handle_issue_request, handle_ticket_pickup, render_issue_page
from issue.edition import read_frozen_edition
from issue.store import initialize_issue_schema
from proof.desk import handle_pair_selection, handle_proof_request, read_proof_page, render_proof_page
from proof.preview import initialize_preview_schema
from proof.selection import initialize_selection_schema
from show.desk import handle_rehearsal_form, render_rehearsal_page
from show.program import initialize_rehearsal_schema, register_show
from show.readings import record_reading
from theatre import DeskError, View, desk_server, form_numbers, json_text, link, open_store, transaction


SAMPLE = Path(__file__).resolve().parent.parent / 'examples' / 'fixed-show.json'


def initialize_control_store(db):
    initialize_rehearsal_schema(db)
    initialize_preview_schema(db)
    initialize_selection_schema(db)
    initialize_issue_schema(db)
    initialize_intake_schema(db)
    initialize_report_schema(db)
    db.execute('CREATE TABLE IF NOT EXISTS imported_samples (sample_id TEXT PRIMARY KEY)')


def initialize_demo(db):
    sample = json.loads(SAMPLE.read_text(encoding='utf-8'))
    sample_id = sample['sample_id']
    with transaction(db):
        if db.execute('SELECT 1 FROM imported_samples WHERE sample_id = ?', (sample_id,)).fetchone():
            return {'sample_id': sample_id, 'show_id': sample['show_id'], 'imported': False}
        show = register_show(db, sample['show_id'], sample['lower'], sample['upper'], sample['station_a'], sample['station_b'])
        for reading in sample['readings']:
            record_reading(db, show.show_id, **reading)
        db.execute('INSERT INTO imported_samples VALUES (?)', (sample_id,))
        return {'sample_id': sample_id, 'show_id': show.show_id, 'imported': True}


def _dispatch(db, method, path, fields, is_form):
    if is_form:
        fields = form_numbers(fields, 'lower', 'upper', 'gear', 'brightness', 'gear_a', 'gear_b')
    show_id = fields.get('show_id')
    proof_id = fields.get('proof_id')
    edition_id = fields.get('edition_id')
    match method, path:
        case 'GET', '/':
            pages = (('/rehearsal', '排练录入'), ('/proof', '固定档校样'), ('/issue', '双台发行'),
                     ('/closeout', '回交与封场'), ('/reports', '终场查阅'))
            body = '<ul>' + ''.join(f'<li>{link(url, title)}</li>' for url, title in pages) + '</ul>'
            return View('舞监值班台', {'pages': [url for url, _ in pages]}, body)
        case 'GET', '/rehearsal':
            with transaction(db, write=False):
                return render_rehearsal_page(db, show_id)
        case 'POST', '/rehearsal':
            return handle_rehearsal_form(db, fields)
        case 'GET', '/proof':
            return read_proof_page(db, proof_id) if proof_id is not None else render_proof_page()
        case 'POST', '/proof':
            return handle_proof_request(db, show_id)
        case 'POST', '/proof/select':
            return handle_pair_selection(db, fields)
        case 'GET', '/issue':
            edition = read_frozen_edition(db, edition_id)[0] if edition_id is not None else None
            return render_issue_page(edition)
        case 'POST', '/issue':
            return handle_issue_request(db, fields)
        case 'POST', '/issue/ticket':
            return handle_ticket_pickup(db, fields)
        case 'GET', '/closeout':
            with transaction(db, write=False):
                return render_closeout_page(db, show_id, edition_id)
        case 'POST', '/closeout/return':
            return handle_receipt_return(db, fields)
        case 'POST', '/closeout/seal':
            return handle_seal_request(db, fields)
        case 'GET', '/reports':
            return handle_report_lookup(db, fields.get('report_id'))
        case _:
            raise DeskError(404, '查无此总台入口')


def run_control_desk(path, port):
    with open_store(path) as db:
        initialize_control_store(db)

    def dispatch(method, route, fields, is_form):
        with open_store(path) as db:
            return _dispatch(db, method, route, fields, is_form)

    return desk_server(port, dispatch)


def main():
    parser = argparse.ArgumentParser(description='舞监值班台')
    commands = parser.add_subparsers(dest='command', required=True)
    seed = commands.add_parser('seed')
    seed.add_argument('--db', required=True)
    serve = commands.add_parser('serve')
    serve.add_argument('--db', required=True)
    serve.add_argument('--port', type=int, default=8000)
    args = parser.parse_args()
    try:
        if args.command == 'seed':
            with open_store(args.db) as db:
                initialize_control_store(db)
                print(json_text(initialize_demo(db)))
            return
        with run_control_desk(args.db, args.port) as server:
            server.serve_forever()
    except DeskError as error:
        parser.exit(1, f'{error}\n')
    except KeyboardInterrupt:
        return


if __name__ == '__main__':
    main()
