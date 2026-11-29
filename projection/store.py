from dataclasses import dataclass

from issue.tickets import FixedTicket, decode_ticket, encode_ticket
from projection.receipts import decode_receipt, encode_receipt
from theatre import DeskError, side_code, text, transaction


@dataclass(frozen=True)
class LocalInstallation:
    ticket: FixedTicket
    state: str
    light_sequence: int | None


def initialize_projection_store(db, side, station):
    identity = (side_code(side), text(station, '台端身份'))
    db.executescript('''
        CREATE TABLE IF NOT EXISTS station_identity (
            singleton INTEGER PRIMARY KEY CHECK (singleton = 1),
            side TEXT NOT NULL,
            station TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS installations (
            ticket_id TEXT PRIMARY KEY,
            ticket TEXT NOT NULL,
            state TEXT NOT NULL CHECK (state IN ('ready', 'lit', 'dark')),
            light_sequence INTEGER
        );
        CREATE UNIQUE INDEX IF NOT EXISTS one_lit_installation ON installations(state) WHERE state = 'lit';
        CREATE TABLE IF NOT EXISTS operations (
            sequence INTEGER PRIMARY KEY,
            operation_id TEXT NOT NULL UNIQUE,
            ticket_id TEXT NOT NULL REFERENCES installations,
            receipt TEXT NOT NULL
        );
        CREATE INDEX IF NOT EXISTS operations_by_ticket ON operations(ticket_id);
    ''')
    with local_transaction(db):
        db.execute('INSERT INTO station_identity VALUES (1, ?, ?) ON CONFLICT DO NOTHING', identity)
        if get_station_identity(db) != identity:
            raise DeskError(409, '此库已绑定另一台身份')


def local_transaction(db):
    return transaction(db)


def get_station_identity(db):
    row = db.execute('SELECT side, station FROM station_identity WHERE singleton = 1').fetchone()
    if row is None:
        raise DeskError(409, '台库尚未绑定身份')
    return tuple(row)


def find_installation(db, ticket_id):
    row = db.execute('SELECT ticket, state, light_sequence FROM installations WHERE ticket_id = ?',
                     (ticket_id,)).fetchone()
    return LocalInstallation(decode_ticket(row['ticket']), row['state'], row['light_sequence']) if row else None


def save_installation(db, installation):
    db.execute('''
        INSERT INTO installations VALUES (?, ?, ?, ?)
        ON CONFLICT(ticket_id) DO UPDATE SET state = excluded.state, light_sequence = excluded.light_sequence
    ''', (installation.ticket.ticket_id, encode_ticket(installation.ticket), installation.state, installation.light_sequence))


def lit_ticket_id(db):
    row = db.execute("SELECT ticket_id FROM installations WHERE state = 'lit'").fetchone()
    return row['ticket_id'] if row else None


def count_operations(db, ticket_id):
    return db.execute('SELECT COUNT(*) FROM operations WHERE ticket_id = ?', (ticket_id,)).fetchone()[0]


def next_operation_sequence(db):
    return db.execute('SELECT COALESCE(MAX(sequence), 0) + 1 FROM operations').fetchone()[0]


def find_receipt(db, operation_id):
    row = db.execute('SELECT receipt FROM operations WHERE operation_id = ?', (operation_id,)).fetchone()
    return decode_receipt(row['receipt']) if row is not None else None


def save_receipt(db, receipt):
    db.execute('INSERT INTO operations VALUES (?, ?, ?, ?)',
               (receipt.sequence, receipt.operation_id, receipt.ticket_id, encode_receipt(receipt)))
