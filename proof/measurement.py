from dataclasses import dataclass

from show.lamp_setup import StagePosition, list_positions
from show.program import get_show
from show.readings import Reading, list_current_readings
from show.screen import ScreenTarget, get_target


@dataclass(frozen=True)
class MeasurementSnapshot:
    show_id: str
    target: ScreenTarget
    positions: tuple[StagePosition, ...]
    readings: tuple[Reading, ...]

    @classmethod
    def from_saved(cls, saved):
        return cls(saved['show_id'], ScreenTarget(**saved['target']),
                   tuple(StagePosition(**row) for row in saved['positions']),
                   tuple(Reading(**row) for row in saved['readings']))


def capture_measurements(db, show_id):
    """Capture inputs inside the transaction that will consume the snapshot."""
    show = get_show(db, show_id)
    return MeasurementSnapshot(show.show_id, get_target(db, show.show_id),
                               list_positions(db, show.show_id), list_current_readings(db, show.show_id))


def measurement_identity(snapshot):
    return (snapshot.show_id, snapshot.target.target_id, snapshot.positions,
            tuple(reading.reading_id for reading in snapshot.readings))
