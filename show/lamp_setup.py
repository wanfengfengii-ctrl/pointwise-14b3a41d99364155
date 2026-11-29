from dataclasses import dataclass

from theatre import DeskError, side_code, text


@dataclass(frozen=True)
class StagePosition:
    side: str
    station: str
    revision: int


def initialize_position_schema(db):
    db.execute('''
        CREATE TABLE IF NOT EXISTS stage_positions (
            show_id TEXT NOT NULL REFERENCES shows,
            side TEXT NOT NULL CHECK (side IN ('A', 'B')),
            station TEXT NOT NULL,
            revision INTEGER NOT NULL,
            PRIMARY KEY (show_id, side)
        )
    ''')


def register_positions(db, show_id, station_a, station_b):
    station_a = text(station_a, '甲台身份')
    station_b = text(station_b, '乙台身份')
    if station_a == station_b:
        raise DeskError(422, '两台身份须不同')
    for side, station in (('A', station_a), ('B', station_b)):
        db.execute('''
            INSERT INTO stage_positions VALUES (?, ?, ?, 1)
            ON CONFLICT(show_id, side) DO UPDATE SET
                station = excluded.station, revision = stage_positions.revision + 1
            WHERE stage_positions.station <> excluded.station
        ''', (show_id, side, station))
    return list_positions(db, show_id)


def list_positions(db, show_id):
    rows = db.execute(
        'SELECT side, station, revision FROM stage_positions WHERE show_id = ? ORDER BY side', (show_id,)
    )
    return tuple(StagePosition(*row) for row in rows)


def require_position(db, show_id, side):
    side_code(side)
    for position in list_positions(db, show_id):
        if position.side == side:
            return position
    raise DeskError(422, '本场没有此台位')
