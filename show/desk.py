from dataclasses import asdict

from show.lamp_setup import list_positions, register_positions
from show.program import get_show, register_show
from show.readings import list_current_readings, record_reading
from show.screen import get_target, save_target
from theatre import DeskError, View, form, h, link, transaction


TARGET_FIELDS = (('lower', '幕布下限'), ('upper', '幕布上限'))
STATION_FIELDS = (('station_a', '甲台身份'), ('station_b', '乙台身份'))


def handle_rehearsal_form(db, fields):
    action = fields.get('action')
    with transaction(db):
        if action == 'register':
            program = register_show(db, fields.get('show_id'), fields.get('lower'), fields.get('upper'),
                                    fields.get('station_a'), fields.get('station_b'))
            show_id = program.show_id
        else:
            show_id = get_show(db, fields.get('show_id')).show_id
            if action == 'target':
                save_target(db, show_id, fields.get('lower'), fields.get('upper'))
            elif action == 'positions':
                register_positions(db, show_id, fields.get('station_a'), fields.get('station_b'))
            elif action == 'reading':
                record_reading(db, show_id, fields.get('side'), fields.get('gear'), fields.get('brightness'))
            else:
                raise DeskError(422, '未知排练操作')
        return render_rehearsal_page(db, show_id)


def render_rehearsal_page(db, show_id=None):
    if show_id is None:
        lookup = form('/rehearsal', '打开场次', (('show_id', '场号'),), method='get')
        registration = form('/rehearsal', '登记场次', (('show_id', '场号'),) + TARGET_FIELDS + STATION_FIELDS,
                            hidden={'action': 'register'})
        return View('排练录入', {}, lookup + registration)
    program = get_show(db, show_id)
    target = get_target(db, program.show_id)
    positions = list_positions(db, program.show_id)
    readings = list_current_readings(db, program.show_id)
    data = {'show_id': program.show_id, 'target': asdict(target),
            'positions': [asdict(position) for position in positions],
            'readings': [asdict(reading) for reading in readings]}
    body = f'<p>场次 {h(show_id)} · 幕布 {h(target.lower)}–{h(target.upper)} 格</p>'
    body += '<ul>' + ''.join(f'<li>{h(p.side)} 台 · {h(p.station)}</li>' for p in positions) + '</ul>'
    body += '<table><tr><th>台位</th><th>档</th><th>亮度格</th><th>读数号</th></tr>'
    for reading in readings:
        body += f'<tr><td>{h(reading.side)}</td><td>{h(reading.gear)}</td><td>{h(reading.brightness)}</td><td>{h(reading.reading_id)}</td></tr>'
    body += '</table>'
    if not readings:
        body += '<p>本场尚未录入有效读数。</p>'
    for action, label, fields in (
        ('reading', '录入读数', (('side', '台位 A 或 B'), ('gear', '档号'), ('brightness', '亮度格'))),
        ('target', '更正幕布目标', TARGET_FIELDS),
        ('positions', '更正台位绑定', STATION_FIELDS),
    ):
        body += form('/rehearsal', label, fields, hidden={'show_id': show_id, 'action': action})
    body += form('/proof', '生成本场校样', hidden={'show_id': show_id})
    body += link('/rehearsal', '打开其他场次')
    return View('排练录入', data, body)
