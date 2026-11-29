from dataclasses import dataclass
from itertools import product

from proof.measurement import MeasurementSnapshot
from show.readings import Reading


@dataclass(frozen=True)
class FixedPair:
    a: Reading
    b: Reading
    total: int

    @classmethod
    def from_saved(cls, saved):
        return cls(Reading(**saved['a']), Reading(**saved['b']), saved['total'])


def calculate_pairs(snapshot: MeasurementSnapshot):
    a_readings = sorted((r for r in snapshot.readings if r.side == 'A'), key=lambda r: r.gear)
    b_readings = sorted((r for r in snapshot.readings if r.side == 'B'), key=lambda r: r.gear)
    pairs = []
    for a_reading, b_reading in product(a_readings, b_readings):
        total = a_reading.brightness + b_reading.brightness
        if snapshot.target.lower <= total <= snapshot.target.upper:
            pairs.append(FixedPair(a_reading, b_reading, total))
    return tuple(pairs)
