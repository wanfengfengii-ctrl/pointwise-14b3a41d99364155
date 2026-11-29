from dataclasses import asdict

from closeout.coverage import assess_coverage
from closeout.intake import accept_receipt, list_returned_receipts, require_closeout_edition
from closeout.report import get_closeout_report, seal_closeout
from theatre import View, artifact, form, h, link, transaction


SLOT_NAMES = {'A:light': '甲亮', 'A:off': '甲熄', 'B:light': '乙亮', 'B:off': '乙熄'}


def handle_receipt_return(db, fields):
    show_id, edition_id = fields.get('show_id'), fields.get('edition_id')
    accept_receipt(db, show_id, edition_id, fields.get('receipt'))
    with transaction(db, write=False):
        return render_closeout_page(db, show_id, edition_id)


def handle_seal_request(db, fields):
    report = seal_closeout(db, fields.get('show_id'), fields.get('edition_id'))
    return _render_report(report)


def handle_report_lookup(db, report_id):
    if report_id is None:
        return View('终场查阅', {}, form('/reports', '按号查终场件', (('report_id', '终场号'),), method='get'))
    return _render_report(get_closeout_report(db, report_id))


def _render_report(report):
    body = f'<p>终场号 {h(report.report_id)} · {h(report.show_id)} · 发行 {h(report.edition_id)}</p>'
    for side, station in sorted(report.stations.items()):
        body += f'<h2>{h(side)} 台 · 实用档 {h(station["gear"])}</h2>'
        reading = station['reading']
        body += f'<p>原读数 {h(reading["reading_id"])} · {h(reading["brightness"])} 格</p>'
        body += artifact('原单', station['ticket'])
        body += artifact('亮幕原执', station['light'])
        body += artifact('熄幕原执', station['off'])
    body += link('/reports', '查其他终场件')
    return View('冻结终场件', asdict(report), body)


def render_closeout_page(db, show_id=None, edition_id=None):
    if show_id is None and edition_id is None:
        body = form('/closeout', '查看本场实收', (('show_id', '场号'), ('edition_id', '发行号')), method='get')
        return View('回交与封场', {}, body)
    edition, tickets = require_closeout_edition(db, show_id, edition_id)
    receipts = list_returned_receipts(db, edition.edition_id)
    coverage = assess_coverage(tickets, receipts)
    key = {'show_id': show_id, 'edition_id': edition_id}
    data = {**key, 'received': coverage.received, 'missing': coverage.missing,
            'conflicts': coverage.conflicts, 'receipts': [asdict(receipt) for receipt in receipts]}
    received = '、'.join(SLOT_NAMES[slot] for slot in coverage.received) or '无'
    missing = '、'.join(SLOT_NAMES[slot] for slot in coverage.missing) or '无'
    body = f'<p>{h(show_id)} · {h(edition_id)}</p><p>实收：{h(received)}。欠项：{h(missing)}。</p>'
    for conflict in coverage.conflicts:
        body += f'<p>{h(conflict)}</p>'
    if receipts:
        body += '<ul>' + ''.join(
            f'<li>{h(SLOT_NAMES[f"{receipt.side}:{receipt.action}"])} · {h(receipt.operation_id)} · 台内第 {h(receipt.sequence)} 笔</li>'
            for receipt in receipts
        ) + '</ul>'
    body += form('/closeout/return', '交回原执', (('receipt', '台端原执 JSON'),), hidden=key, multiline=('receipt',))
    if coverage.complete:
        body += form('/closeout/seal', '封场并取终场号', hidden=key)
    body += link('/reports', '按终场号查阅')
    return View('回交与封场', data, body)
