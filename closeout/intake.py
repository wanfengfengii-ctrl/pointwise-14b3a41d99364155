from issue.edition import read_frozen_edition
from projection.receipts import decode_receipt, encode_receipt
from theatre import DeskError, transaction


def initialize_intake_schema(db):
    db.executescript('''
        CREATE TABLE IF NOT EXISTS returned_receipts (
            side TEXT NOT NULL,
            station TEXT NOT NULL,
            operation_id TEXT NOT NULL,
            edition_id TEXT NOT NULL,
            sequence INTEGER NOT NULL,
            receipt TEXT NOT NULL,
            PRIMARY KEY (side, station, operation_id)
        );
        CREATE INDEX IF NOT EXISTS returned_by_edition ON returned_receipts(edition_id, side, sequence);
    ''')


def require_closeout_edition(db, show_id, edition_id):
    edition, tickets = read_frozen_edition(db, edition_id)
    if edition.show_id != show_id:
        raise DeskError(409, '发行与本场不符')
    return edition, tickets


def accept_receipt(db, show_id, edition_id, value):
    receipt = decode_receipt(value)
    with transaction(db):
        edition, tickets = require_closeout_edition(db, show_id, edition_id)
        ticket = tickets[receipt.side]
        if (receipt.show_id, receipt.edition_id, receipt.ticket_id, receipt.station, receipt.gear) != (
            edition.show_id, edition.edition_id, ticket.ticket_id, ticket.station, ticket.gear
        ):
            raise DeskError(409, '实况原执与本场本版原单不符')
        key = (receipt.side, receipt.station, receipt.operation_id)
        existing = db.execute('SELECT receipt FROM returned_receipts WHERE side = ? AND station = ? AND operation_id = ?',
                              key).fetchone()
        if existing is not None:
            if decode_receipt(existing['receipt']) != receipt:
                raise DeskError(409, '已收操作号的原据内容不同')
            return receipt
        if db.execute('SELECT 1 FROM reports WHERE edition_id = ?', (edition_id,)).fetchone():
            raise DeskError(409, '此发行已封场')
        db.execute('INSERT INTO returned_receipts VALUES (?, ?, ?, ?, ?, ?)',
                   (*key, edition_id, receipt.sequence, encode_receipt(receipt)))
        return receipt


def list_returned_receipts(db, edition_id):
    rows = db.execute('''
        SELECT receipt FROM returned_receipts WHERE edition_id = ?
        ORDER BY side, sequence, operation_id
    ''', (edition_id,))
    return tuple(decode_receipt(row['receipt']) for row in rows)
