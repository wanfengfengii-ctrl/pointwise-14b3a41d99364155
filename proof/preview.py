import json
from dataclasses import asdict, dataclass

from proof.measurement import MeasurementSnapshot, capture_measurements
from proof.pairs import FixedPair, calculate_pairs
from theatre import DeskError, json_text, original_number, transaction


@dataclass(frozen=True)
class ProofPreview:
    proof_id: str
    snapshot: MeasurementSnapshot
    pairs: tuple[FixedPair, ...]


def initialize_preview_schema(db):
    db.execute('''
        CREATE TABLE IF NOT EXISTS previews (
            id INTEGER PRIMARY KEY,
            show_id TEXT NOT NULL REFERENCES shows,
            snapshot TEXT NOT NULL,
            pairs TEXT NOT NULL
        )
    ''')


def create_preview(db, show_id):
    with transaction(db):
        snapshot = capture_measurements(db, show_id)
        pairs = calculate_pairs(snapshot)
        cursor = db.execute('INSERT INTO previews(show_id, snapshot, pairs) VALUES (?, ?, ?)',
                            (snapshot.show_id, json_text(asdict(snapshot)), json_text([asdict(pair) for pair in pairs])))
        return ProofPreview(f'P{cursor.lastrowid}', snapshot, pairs)


def get_preview(db, proof_id):
    row = db.execute('SELECT snapshot, pairs FROM previews WHERE id = ?',
                     (original_number(proof_id, 'P'),)).fetchone()
    if row is None:
        raise DeskError(404, '查无此校样')
    snapshot = MeasurementSnapshot.from_saved(json.loads(row['snapshot']))
    pairs = tuple(FixedPair.from_saved(saved) for saved in json.loads(row['pairs']))
    return ProofPreview(proof_id, snapshot, pairs)
