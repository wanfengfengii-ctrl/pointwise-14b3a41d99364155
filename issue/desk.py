from dataclasses import asdict

from issue.edition import claim_ticket, freeze_edition
from theatre import View, artifact, form, h, integer, link


def handle_issue_request(db, fields):
    seen_pair = None
    if 'gear_a' in fields or 'gear_b' in fields:
        seen_pair = (integer(fields.get('gear_a'), '甲档'), integer(fields.get('gear_b'), '乙档'))
    edition = freeze_edition(db, fields.get('show_id'), fields.get('proof_id'), seen_pair)
    return render_issue_page(edition)


def handle_ticket_pickup(db, fields):
    ticket = claim_ticket(db, fields.get('edition_id'), fields.get('side'))
    data = asdict(ticket)
    body = f'<p>{h(ticket.show_id)} · {h(ticket.side)} 台 {h(ticket.station)} · 固定档 {h(ticket.gear)} · {h(ticket.reading.brightness)} 格</p>'
    body += artifact('复制到对应台员网页的原单', data)
    body += link('/issue', '返回本版', edition_id=ticket.edition_id)
    return View('分台原单', {'ticket': data}, body)


def render_issue_page(edition=None):
    if edition is None:
        body = form('/issue', '按所见校样签发', (('show_id', '场号'), ('proof_id', '校样号')))
        body += form('/issue', '查看已发行双台原单', (('edition_id', '发行号'),), method='get')
        return View('双台发行', {}, body)
    body = f'<p>场次 {h(edition.show_id)} · 发行 {h(edition.edition_id)} · 校样 {h(edition.proof_id)}</p>'
    for side, label in (('A', '领取甲台原单'), ('B', '领取乙台原单')):
        body += form('/issue/ticket', label, hidden={'edition_id': edition.edition_id, 'side': side})
    body += link('/closeout', '本版回交与封场', show_id=edition.show_id, edition_id=edition.edition_id)
    return View('双台发行', asdict(edition), body)
