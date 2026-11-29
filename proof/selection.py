from dataclasses import dataclass

from proof.pairs import FixedPair
from proof.preview import get_preview
from theatre import DeskError, integer, original_number, transaction


@dataclass(frozen=True)
class ProofSelection:
    proof_id: str
    pair: FixedPair


def initialize_selection_schema(db):
    db.execute('''
        CREATE TABLE IF NOT EXISTS selections (
            proof_id INTEGER PRIMARY KEY REFERENCES previews(id),
            gear_a INTEGER NOT NULL,
            gear_b INTEGER NOT NULL
        )
    ''')


def _selected_pair(preview, gear_a, gear_b):
    for pair in preview.pairs:
        if (pair.a.gear, pair.b.gear) == (gear_a, gear_b):
            return ProofSelection(preview.proof_id, pair)
    raise DeskError(422, '档对未列入所见校样')


def select_pair(db, proof_id, gear_a, gear_b):
    integer(gear_a, '甲档')
    integer(gear_b, '乙档')
    with transaction(db):
        selection = _selected_pair(get_preview(db, proof_id), gear_a, gear_b)
        db.execute('''
            INSERT INTO selections VALUES (?, ?, ?)
            ON CONFLICT(proof_id) DO UPDATE SET gear_a = excluded.gear_a, gear_b = excluded.gear_b
        ''', (original_number(proof_id, 'P'), gear_a, gear_b))
        return selection


def get_selection(db, proof_id):
    row = db.execute('SELECT gear_a, gear_b FROM selections WHERE proof_id = ?',
                     (original_number(proof_id, 'P'),)).fetchone()
    if row is None:
        return None
    return _selected_pair(get_preview(db, proof_id), *row)
