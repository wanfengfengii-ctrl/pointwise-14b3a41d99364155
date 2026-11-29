from dataclasses import dataclass

from issue.tickets import decode_ticket
from theatre import original_number, transaction


@dataclass(frozen=True)
class FrozenEdition:
    edition_id: str
    show_id: str
    proof_id: str


def initialize_issue_schema(db):
    db.executescript('''
        CREATE TABLE IF NOT EXISTS editions (
            id INTEGER PRIMARY KEY,
            show_id TEXT NOT NULL REFERENCES shows,
            proof_id TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS tickets (
            edition_number INTEGER NOT NULL REFERENCES editions(id),
            side TEXT NOT NULL CHECK (side IN ('A', 'B')),
            ticket TEXT NOT NULL,
            PRIMARY KEY (edition_number, side)
        );
        CREATE TABLE IF NOT EXISTS pickups (
            edition_number INTEGER NOT NULL,
            side TEXT NOT NULL,
            PRIMARY KEY (edition_number, side),
            FOREIGN KEY (edition_number, side) REFERENCES tickets(edition_number, side)
        );
    ''')


def issue_transaction(db):
    return transaction(db)


def insert_edition(db, show_id, proof_id):
    cursor = db.execute('INSERT INTO editions(show_id, proof_id) VALUES (?, ?)', (show_id, proof_id))
    return FrozenEdition(f'E{cursor.lastrowid}', show_id, proof_id)


def find_edition(db, edition_id):
    row = db.execute('SELECT show_id, proof_id FROM editions WHERE id = ?',
                     (original_number(edition_id, 'E'),)).fetchone()
    return FrozenEdition(edition_id, *row) if row is not None else None


def find_ticket(db, edition_id, side):
    row = db.execute('SELECT ticket FROM tickets WHERE edition_number = ? AND side = ?',
                     (original_number(edition_id, 'E'), side)).fetchone()
    return decode_ticket(row['ticket']) if row is not None else None


def record_pickup(db, edition_id, side):
    db.execute('INSERT INTO pickups VALUES (?, ?) ON CONFLICT DO NOTHING',
               (original_number(edition_id, 'E'), side))
