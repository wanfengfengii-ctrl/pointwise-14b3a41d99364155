from dataclasses import asdict, dataclass, fields

from issue.review import IssueReview
from show.readings import Reading
from theatre import DeskError, integer, json_text, object_fields, side_code, text


@dataclass(frozen=True)
class FixedTicket:
    ticket_id: str
    show_id: str
    edition_id: str
    proof_id: str
    side: str
    station: str
    gear: int
    reading: Reading


def create_ticket_pair(review: IssueReview, edition_id):
    selection = review.selection
    return tuple(FixedTicket(f'{edition_id}-{reading.side}', review.show_id, edition_id,
                             selection.proof_id, reading.side, reading.station, reading.gear, reading)
                 for reading in (selection.pair.a, selection.pair.b))


def encode_ticket(ticket):
    return json_text(asdict(ticket))


def decode_ticket(value):
    data = dict(object_fields(value, (field.name for field in fields(FixedTicket))))
    reading_data = object_fields(data['reading'], (field.name for field in fields(Reading)))
    reading = Reading(**reading_data)
    data['reading'] = reading
    ticket = FixedTicket(**data)
    for name in ('ticket_id', 'show_id', 'edition_id', 'proof_id', 'station'):
        text(getattr(ticket, name), name)
    side_code(ticket.side)
    integer(ticket.gear, '固定档号')
    integer(reading.gear, '读数档号')
    integer(reading.brightness, '实测亮度')
    if integer(reading.reading_id, '读数号') < 1:
        raise DeskError(422, '读数号须为正整数')
    if (ticket.show_id, ticket.side, ticket.station, ticket.gear) != (reading.show_id, reading.side, reading.station, reading.gear):
        raise DeskError(422, '原读数与原单归属不符')
    if ticket.ticket_id != f'{ticket.edition_id}-{ticket.side}':
        raise DeskError(422, '原单号与发行台位不符')
    return ticket
