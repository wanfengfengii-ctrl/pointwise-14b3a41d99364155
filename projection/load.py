from issue.tickets import decode_ticket
from projection.store import LocalInstallation, find_installation, get_station_identity, local_transaction, save_installation
from theatre import DeskError, text


def load_fixed_ticket(db, value):
    ticket = decode_ticket(value)
    with local_transaction(db):
        if (ticket.side, ticket.station) != get_station_identity(db):
            raise DeskError(409, '此原单不属于本台')
        current = find_installation(db, ticket.ticket_id)
        if current is not None:
            if current.ticket != ticket:
                raise DeskError(409, '同号原单与已经装入的内容不符')
            return current
        installation = LocalInstallation(ticket, 'ready', None)
        save_installation(db, installation)
        return installation


def get_loaded_ticket(db, ticket_id):
    installation = find_installation(db, text(ticket_id, '原单号'))
    if installation is None:
        raise DeskError(409, '本台未装入此原单')
    return installation.ticket
