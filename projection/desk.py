import argparse
from dataclasses import asdict

from projection.load import get_loaded_ticket, load_fixed_ticket
from projection.output import apply_fixed_action, get_live_output, query_operation
from projection.store import get_station_identity, initialize_projection_store
from theatre import DeskError, View, artifact, desk_server, form, h, link, open_store


STATE_LABELS = {'ready': '已装未亮', 'lit': '已亮', 'dark': '已熄'}


def handle_ticket_load(db, fields):
    installation = load_fixed_ticket(db, fields.get('ticket'))
    return _output_page(db, installation.ticket.ticket_id)


def handle_fixed_action(db, fields):
    receipt = apply_fixed_action(db, fields.get('ticket_id'), fields.get('operation_id'), fields.get('action'))
    return _output_page(db, receipt.ticket_id, receipt)


def handle_receipt_query(db, operation_id):
    receipt = asdict(query_operation(db, operation_id))
    body = f'<p>{h(receipt["operation_id"])} · {h(receipt["action"])} · 台内第 {h(receipt["sequence"])} 笔</p>'
    body += artifact('复制到总台回交页的原执', receipt)
    body += link('/output', '返回本单实显', ticket_id=receipt['ticket_id'])
    return View('台端原执', {'receipt': receipt}, body)


def _output_page(db, ticket_id, receipt=None):
    ticket = get_loaded_ticket(db, ticket_id)
    return render_projection_page(get_station_identity(db), ticket, get_live_output(db, ticket.ticket_id), receipt)


def render_projection_page(identity, ticket=None, output=None, receipt=None):
    side, station = identity
    data = {'side': side, 'station': station}
    body = f'<p>{h(side)} 台 · {h(station)}</p>'
    if ticket is None:
        body += form('/load', '装入本台原单', (('ticket', '原单 JSON'),), multiline=('ticket',))
        body += form('/output', '查看本台实显', (('ticket_id', '原单号'),), method='get')
    else:
        data.update(ticket=asdict(ticket), output=output)
        body += f'<p>{h(ticket.ticket_id)} · 固定档 {h(ticket.gear)} · {h(STATE_LABELS[output["state"]])}</p>'
        if output['state'] == 'lit':
            body += f'<p>实显档 {h(output["gear"])}</p>'
        for action, label in (('light', '亮幕或复领亮幕原执'), ('off', '熄幕或复领熄幕原执')):
            body += form('/action', label, (('operation_id', '操作号'),),
                         hidden={'ticket_id': ticket.ticket_id, 'action': action})
    if receipt is not None:
        data['receipt'] = asdict(receipt)
        body += artifact('复制到总台回交页的原执', data['receipt'])
    body += form('/receipt', '按操作号查原执', (('operation_id', '操作号'),), method='get')
    return View('投影台值守', data, body)


def run_projection_desk(path, port, side, station):
    with open_store(path) as db:
        initialize_projection_store(db, side, station)

    def dispatch(method, route, fields, is_form):
        with open_store(path) as db:
            match method, route:
                case 'GET', '/':
                    return render_projection_page(get_station_identity(db))
                case 'GET', '/output':
                    return _output_page(db, fields.get('ticket_id'))
                case 'GET', '/receipt':
                    return handle_receipt_query(db, fields.get('operation_id'))
                case 'POST', '/load':
                    return handle_ticket_load(db, fields)
                case 'POST', '/action':
                    return handle_fixed_action(db, fields)
                case _:
                    raise DeskError(404, '查无此台端入口')

    return desk_server(port, dispatch)


def main():
    parser = argparse.ArgumentParser(description='投影台值守')
    parser.add_argument('--db', required=True)
    parser.add_argument('--port', type=int, required=True)
    parser.add_argument('--side', choices=('A', 'B'), required=True)
    parser.add_argument('--station', required=True)
    args = parser.parse_args()
    try:
        with run_projection_desk(args.db, args.port, args.side, args.station) as server:
            server.serve_forever()
    except DeskError as error:
        parser.exit(1, f'{error}\n')
    except KeyboardInterrupt:
        return


if __name__ == '__main__':
    main()
