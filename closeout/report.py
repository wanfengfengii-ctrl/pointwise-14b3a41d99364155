import json
from dataclasses import asdict, dataclass

from closeout.coverage import assess_coverage
from closeout.intake import list_returned_receipts, require_closeout_edition
from theatre import DeskError, json_text, original_number, transaction


@dataclass(frozen=True)
class CloseoutReport:
    report_id: str
    show_id: str
    edition_id: str
    stations: dict


def initialize_report_schema(db):
    db.execute('''
        CREATE TABLE IF NOT EXISTS reports (
            id INTEGER PRIMARY KEY,
            show_id TEXT NOT NULL REFERENCES shows,
            edition_id TEXT NOT NULL UNIQUE,
            stations TEXT NOT NULL
        )
    ''')


def _read_row(row):
    return CloseoutReport(f'R{row["id"]}', row['show_id'], row['edition_id'], json.loads(row['stations']))


def seal_closeout(db, show_id, edition_id):
    with transaction(db):
        edition, tickets = require_closeout_edition(db, show_id, edition_id)
        existing = db.execute('SELECT * FROM reports WHERE edition_id = ?', (edition_id,)).fetchone()
        if existing is not None:
            return _read_row(existing)
        coverage = assess_coverage(tickets, list_returned_receipts(db, edition_id))
        if not coverage.complete:
            raise DeskError(409, '终场原据未齐或存在冲突', received=coverage.received,
                            missing=coverage.missing, conflicts=coverage.conflicts)
        stations = {}
        for side, ticket in tickets.items():
            light = coverage.receipts_by_slot[f'{side}:light']
            off = coverage.receipts_by_slot[f'{side}:off']
            stations[side] = {'gear': light.gear, 'reading': asdict(ticket.reading),
                              'ticket': asdict(ticket), 'light': asdict(light), 'off': asdict(off)}
        cursor = db.execute('INSERT INTO reports(show_id, edition_id, stations) VALUES (?, ?, ?)',
                            (edition.show_id, edition.edition_id, json_text(stations)))
        return CloseoutReport(f'R{cursor.lastrowid}', edition.show_id, edition.edition_id, stations)


def get_closeout_report(db, report_id):
    row = db.execute('SELECT * FROM reports WHERE id = ?', (original_number(report_id, 'R'),)).fetchone()
    if row is None:
        raise DeskError(404, '查无此终场号')
    return _read_row(row)
