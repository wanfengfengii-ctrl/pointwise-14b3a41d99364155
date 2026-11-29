from dataclasses import dataclass

from show.lamp_setup import require_position
from theatre import integer


@dataclass(frozen=True)
class Reading:
    reading_id: int
    show_id: str
    side: str
    station: str
    gear: int
    brightness: int


def initialize_reading_schema(db):
    db.executescript('''
        CREATE TABLE IF NOT EXISTS readings (
            reading_id INTEGER PRIMARY KEY,
            show_id TEXT NOT NULL,
            side TEXT NOT NULL,
            position_revision INTEGER NOT NULL,
            gear INTEGER NOT NULL,
            brightness INTEGER NOT NULL,
            FOREIGN KEY (show_id, side) REFERENCES stage_positions(show_id, side)
        );
        CREATE INDEX IF NOT EXISTS reading_history
            ON readings(show_id, side, position_revision, gear, reading_id);
    ''')


def record_reading(db, show_id, side, gear, brightness):
    position = require_position(db, show_id, side)
    integer(gear, '档号')
    integer(brightness, '实测亮度')
    cursor = db.execute('''
        INSERT INTO readings (show_id, side, position_revision, gear, brightness)
        VALUES (?, ?, ?, ?, ?)
    ''', (show_id, side, position.revision, gear, brightness))
    return Reading(cursor.lastrowid, show_id, side, position.station, gear, brightness)


def list_current_readings(db, show_id):
    rows = db.execute('''
        WITH current AS (
            SELECT r.side, r.gear, MAX(r.reading_id) AS reading_id
            FROM readings AS r
            JOIN stage_positions AS p ON p.show_id = r.show_id AND p.side = r.side
                AND p.revision = r.position_revision
            WHERE r.show_id = ?
            GROUP BY r.side, r.gear
        )
        SELECT r.reading_id, r.show_id, r.side, p.station, r.gear, r.brightness
        FROM current AS c JOIN readings AS r ON r.reading_id = c.reading_id
        JOIN stage_positions AS p ON p.show_id = r.show_id AND p.side = r.side
        ORDER BY r.side, r.gear
    ''', (show_id,))
    return tuple(Reading(*row) for row in rows)
