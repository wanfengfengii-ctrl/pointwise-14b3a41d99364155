from projection.load import get_loaded_ticket
from projection.receipts import OperationReceipt, match_replay
from projection.store import (
    LocalInstallation, count_operations, find_installation, find_receipt, lit_ticket_id,
    local_transaction, next_operation_sequence, save_installation, save_receipt,
)
from theatre import DeskError, text, transaction


def apply_fixed_action(db, ticket_id, operation_id, action):
    ticket_id = text(ticket_id, '原单号')
    operation_id = text(operation_id, '操作号')
    with local_transaction(db):
        original = find_receipt(db, operation_id)
        if original is not None:
            if not match_replay(original, ticket_id, action):
                raise DeskError(409, '该操作号已用于其他参数')
            return original
        if action not in ('light', 'off'):
            raise DeskError(422, '请指定亮幕或熄幕')
        ticket = get_loaded_ticket(db, ticket_id)
        installation = find_installation(db, ticket_id)
        required_state = 'ready' if action == 'light' else 'lit'
        if installation.state != required_state:
            raise DeskError(409, '本台实况不允许首次办理此动作')
        if action == 'light' and lit_ticket_id(db) is not None:
            raise DeskError(409, '本台已有另一张原单正在亮幕')
        sequence = next_operation_sequence(db)
        light_sequence = sequence if action == 'light' else installation.light_sequence
        state = 'lit' if action == 'light' else 'dark'
        receipt = OperationReceipt(operation_id, sequence, ticket.show_id, ticket.edition_id,
                                   ticket.ticket_id, ticket.side, ticket.station, action, ticket.gear, light_sequence)
        save_installation(db, LocalInstallation(ticket, state, light_sequence))
        save_receipt(db, receipt)
        return receipt


def get_live_output(db, ticket_id):
    with transaction(db, write=False):
        current = find_installation(db, text(ticket_id, '原单号'))
        if current is None:
            raise DeskError(409, '本台未装入此原单')
        return {'ticket_id': ticket_id, 'state': current.state,
                'gear': current.ticket.gear if current.state == 'lit' else None,
                'operation_count': count_operations(db, ticket_id)}


def query_operation(db, operation_id):
    receipt = find_receipt(db, text(operation_id, '操作号'))
    if receipt is None:
        raise DeskError(404, '查无本台此操作号')
    return receipt
