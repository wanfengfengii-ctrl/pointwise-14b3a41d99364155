from issue.review import review_for_issue
from issue.store import find_edition, find_ticket, insert_edition, issue_transaction, record_pickup
from issue.tickets import create_ticket_pair, encode_ticket
from theatre import DeskError, original_number, side_code


def freeze_edition(db, show_id, proof_id, seen_pair=None):
    with issue_transaction(db):
        review = review_for_issue(db, show_id, proof_id, seen_pair)
        edition = insert_edition(db, review.show_id, proof_id)
        tickets = create_ticket_pair(review, edition.edition_id)
        number = original_number(edition.edition_id, 'E')
        db.executemany('INSERT INTO tickets VALUES (?, ?, ?)',
                       [(number, ticket.side, encode_ticket(ticket)) for ticket in tickets])
        return edition


def claim_ticket(db, edition_id, side):
    side_code(side)
    with issue_transaction(db):
        ticket = find_ticket(db, edition_id, side)
        if ticket is None:
            raise DeskError(404, '查无此台原单')
        record_pickup(db, edition_id, side)
        return ticket


def read_frozen_edition(db, edition_id):
    edition = find_edition(db, edition_id)
    if edition is None:
        raise DeskError(404, '查无此发行')
    tickets = {side: find_ticket(db, edition_id, side) for side in ('A', 'B')}
    if any(ticket is None for ticket in tickets.values()):
        raise DeskError(409, '发行的双台原单不齐')
    return edition, tickets
