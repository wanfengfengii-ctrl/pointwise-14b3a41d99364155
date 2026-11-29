from dataclasses import asdict

from proof.preview import create_preview, get_preview
from proof.selection import get_selection, select_pair
from theatre import View, form, h, link, transaction


def handle_proof_request(db, show_id):
    return render_proof_page(create_preview(db, show_id))


def handle_pair_selection(db, fields):
    proof_id = fields.get('proof_id')
    selection = select_pair(db, proof_id, fields.get('gear_a'), fields.get('gear_b'))
    return render_proof_page(get_preview(db, proof_id), selection)


def read_proof_page(db, proof_id):
    with transaction(db, write=False):
        return render_proof_page(get_preview(db, proof_id), get_selection(db, proof_id))


def _describe_pair(pair):
    return (f'甲档 {h(pair.a.gear)}：{h(pair.a.brightness)} 格（读数 {h(pair.a.reading_id)}），'
            f'乙档 {h(pair.b.gear)}：{h(pair.b.brightness)} 格（读数 {h(pair.b.reading_id)}），'
            f'合光 {h(pair.total)} 格')


def render_proof_page(preview=None, selection=None):
    if preview is None:
        body = form('/proof', '生成校样', (('show_id', '场号'),))
        body += form('/proof', '查所见校样', (('proof_id', '校样号'),), method='get')
        return View('固定档校样', {}, body)
    snapshot = preview.snapshot
    data = asdict(preview)
    data['selection'] = asdict(selection) if selection else None
    body = f'<p>{h(snapshot.show_id)} · 校样 {h(preview.proof_id)} · 幕布 {h(snapshot.target.lower)}–{h(snapshot.target.upper)} 格</p>'
    if selection:
        body += f'<p>已选：{_describe_pair(selection.pair)}</p>'
        body += form('/issue', '签发所选档对', hidden={'show_id': snapshot.show_id, 'proof_id': preview.proof_id,
                                                       'gear_a': selection.pair.a.gear, 'gear_b': selection.pair.b.gear})
    if not preview.pairs:
        body += '<p>无可发校样</p>'
    for pair in preview.pairs:
        body += f'<p>{_describe_pair(pair)}</p>'
        body += form('/proof/select', '选定此档对', hidden={'proof_id': preview.proof_id,
                                                            'gear_a': pair.a.gear, 'gear_b': pair.b.gear})
    body += link('/rehearsal', '返回本场排练', show_id=snapshot.show_id)
    return View('固定档校样', data, body)
