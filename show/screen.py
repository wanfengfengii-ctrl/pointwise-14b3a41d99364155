from dataclasses import dataclass

from theatre import DeskError, integer


@dataclass(frozen=True)
class ScreenTarget:
    target_id: int
    lower: int
    upper: int


def initialize_screen_schema(db):
    db.executescript('''
        CREATE TABLE IF NOT EXISTS screen_targets (
            target_id INTEGER PRIMARY KEY,
            show_id TEXT NOT NULL REFERENCES shows,
            lower INTEGER NOT NULL,
            upper INTEGER NOT NULL,
            CHECK (lower <= upper)
        );
        CREATE INDEX IF NOT EXISTS screen_by_show ON screen_targets(show_id, target_id);
    ''')


def validate_target(lower, upper):
    integer(lower, '幕布下限')
    integer(upper, '幕布上限')
    if lower > upper:
        raise DeskError(422, '幕布下限不能大于上限')
    return lower, upper


def save_target(db, show_id, lower, upper):
    validate_target(lower, upper)
    cursor = db.execute(
        'INSERT INTO screen_targets(show_id, lower, upper) VALUES (?, ?, ?)',
        (show_id, lower, upper),
    )
    return ScreenTarget(cursor.lastrowid, lower, upper)


def get_target(db, show_id):
    row = db.execute(
        'SELECT target_id, lower, upper FROM screen_targets WHERE show_id = ? ORDER BY target_id DESC LIMIT 1',
        (show_id,),
    ).fetchone()
    if row is None:
        raise DeskError(404, '场次尚无幕布目标')
    return ScreenTarget(*row)
