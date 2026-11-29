from dataclasses import dataclass

from show.lamp_setup import initialize_position_schema, register_positions
from show.readings import initialize_reading_schema
from show.screen import initialize_screen_schema, save_target
from theatre import DeskError, text


@dataclass(frozen=True)
class ShowProgram:
    show_id: str


def initialize_rehearsal_schema(db):
    db.execute('CREATE TABLE IF NOT EXISTS shows (show_id TEXT PRIMARY KEY)')
    initialize_screen_schema(db)
    initialize_position_schema(db)
    initialize_reading_schema(db)


def register_show(db, show_id, lower, upper, station_a, station_b):
    """Create a show and its configuration within the caller's write transaction."""
    show_id = text(show_id, '场号')
    if db.execute('SELECT 1 FROM shows WHERE show_id = ?', (show_id,)).fetchone():
        raise DeskError(409, '场次已登记，请打开原场次更正')
    db.execute('INSERT INTO shows VALUES (?)', (show_id,))
    save_target(db, show_id, lower, upper)
    register_positions(db, show_id, station_a, station_b)
    return ShowProgram(show_id)


def get_show(db, show_id):
    show_id = text(show_id, '场号')
    if not db.execute('SELECT 1 FROM shows WHERE show_id = ?', (show_id,)).fetchone():
        raise DeskError(404, '查无此场次')
    return ShowProgram(show_id)
