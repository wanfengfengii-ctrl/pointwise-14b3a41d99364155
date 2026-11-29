from dataclasses import asdict, dataclass, fields

from theatre import DeskError, integer, json_text, object_fields, side_code, text


@dataclass(frozen=True)
class OperationReceipt:
    operation_id: str
    sequence: int
    show_id: str
    edition_id: str
    ticket_id: str
    side: str
    station: str
    action: str
    gear: int
    light_sequence: int


def encode_receipt(receipt):
    return json_text(asdict(receipt))


def decode_receipt(value):
    data = object_fields(value, (field.name for field in fields(OperationReceipt)))
    receipt = OperationReceipt(**data)
    for name in ('operation_id', 'show_id', 'edition_id', 'ticket_id', 'station'):
        text(getattr(receipt, name), name)
    side_code(receipt.side)
    if receipt.action not in ('light', 'off'):
        raise DeskError(422, '原执动作非法')
    integer(receipt.gear, '实用档')
    for name in ('sequence', 'light_sequence'):
        if integer(getattr(receipt, name), name) < 1:
            raise DeskError(422, '实办序号须为正整数')
    return receipt


def match_replay(receipt, ticket_id, action):
    return (receipt.ticket_id, receipt.action) == (ticket_id, action)
