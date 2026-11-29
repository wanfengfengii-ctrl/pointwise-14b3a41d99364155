import json
import re
import sqlite3
from contextlib import closing, contextmanager
from dataclasses import dataclass
from html import escape
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlencode, urlsplit


class DeskError(Exception):
    def __init__(self, status, message, **details):
        super().__init__(message)
        self.status = status
        self.details = details


def text(value, label):
    if not isinstance(value, str) or not value.strip():
        raise DeskError(422, f'{label}必须填写')
    return value.strip()


def integer(value, label):
    if type(value) is not int or not -(2**63) <= value < 2**63:
        raise DeskError(422, f'{label}须为整数')
    return value


def side_code(value):
    if value not in ('A', 'B'):
        raise DeskError(422, '未知台位，请使用 A 或 B')
    return value


def original_number(value, prefix):
    if isinstance(value, str) and re.fullmatch(prefix + r'[1-9][0-9]{0,18}', value):
        number = int(value[1:])
        if number < 2**63:
            return number
    return None


def json_text(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True)


def object_fields(value, fields):
    if isinstance(value, str):
        try:
            value = json.loads(value)
        except ValueError:
            raise DeskError(422, '原件须为 JSON 对象') from None
    if not isinstance(value, dict) or set(value) != set(fields):
        raise DeskError(422, '原件字段不全或不符')
    return value


def open_store(path):
    db = sqlite3.connect(path, isolation_level=None)
    db.row_factory = sqlite3.Row
    db.execute('PRAGMA foreign_keys = ON')
    return closing(db)


@contextmanager
def transaction(db, *, write=True):
    db.execute('BEGIN IMMEDIATE' if write else 'BEGIN')
    try:
        yield
        db.commit()
    except BaseException:
        db.rollback()
        raise


def h(value):
    return escape(str(value), quote=True)


def link(path, label, **query):
    url = path + ('?' + urlencode(query) if query else '')
    return f'<a href="{h(url)}">{h(label)}</a>'


def form(path, label, fields=(), *, hidden=None, method='post', multiline=()):
    controls = ''.join(
        f'<input type="hidden" name="{h(key)}" value="{h(value)}">'
        for key, value in (hidden or {}).items()
    )
    for key, title in fields:
        if key in multiline:
            control = f'<textarea name="{h(key)}" rows="5" required></textarea>'
        else:
            control = f'<input name="{h(key)}" required>'
        controls += f'<label>{h(title)} {control}</label>'
    return f'<form action="{h(path)}" method="{h(method)}">{controls}<button>{h(label)}</button></form>'


def artifact(label, value):
    return f'<label>{h(label)}<textarea readonly rows="8">{h(json_text(value))}</textarea></label>'


@dataclass(frozen=True)
class View:
    title: str
    data: dict
    body: str = ''
    status: int = 200

    def html(self):
        return (
            '<!doctype html><html lang="zh-CN"><meta charset="utf-8">'
            '<meta name="viewport" content="width=device-width,initial-scale=1">'
            f'<title>{h(self.title)}</title><style>'
            'body{max-width:56rem;margin:2rem auto;padding:0 1rem;font:1rem/1.65 system-ui;color:#28231e;background:#faf6ef}'
            'a{color:#93401f} form{padding:.8rem;margin:.7rem 0;border:1px solid #d7c9bb}'
            'label{display:block;margin:.3rem 0}textarea{display:block;width:100%;box-sizing:border-box}'
            'button,input,textarea{font:inherit}table{border-collapse:collapse}td,th{padding:.3rem .7rem;border:1px solid #d7c9bb}'
            'pre{white-space:pre-wrap;overflow-wrap:anywhere}</style>'
            f'<nav>{link("/", "值班首页")}</nav><main><h1>{h(self.title)}</h1>{self.body}</main></html>'
        )


def form_numbers(fields, *names):
    converted = dict(fields)
    for name in names:
        raw = converted.get(name)
        if isinstance(raw, str) and re.fullmatch(r'[+-]?[0-9]{1,19}', raw):
            converted[name] = int(raw)
    return converted


def _fields(encoded):
    fields = parse_qs(encoded, keep_blank_values=True)
    if any(len(values) != 1 for values in fields.values()):
        raise DeskError(422, '每个参数只能提交一次')
    return {key: values[0] for key, values in fields.items()}


def desk_server(port, dispatch):
    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            self.respond('GET')

        def do_POST(self):
            self.respond('POST')

        def log_message(self, format, *args):
            pass

        def payload(self):
            try:
                length = int(self.headers.get('Content-Length', '0'))
                if not 0 <= length <= 1_048_576:
                    raise DeskError(413, '提交内容过大')
                body = self.rfile.read(length).decode('utf-8')
                content_type = self.headers.get_content_type()
                if content_type == 'application/json':
                    value = json.loads(body)
                    if not isinstance(value, dict):
                        raise ValueError('expected an object')
                    return value, False
                if content_type == 'application/x-www-form-urlencoded':
                    return _fields(body), True
                raise DeskError(415, '请提交表单或 JSON')
            except ValueError:
                raise DeskError(422, '请求正文不能解析') from None

        def respond(self, method):
            try:
                url = urlsplit(self.path)
                fields, is_form = self.payload() if method == 'POST' else (_fields(url.query), False)
                view = dispatch(method, url.path, fields, is_form)
            except DeskError as error:
                data = {'error': str(error), **error.details}
                view = View('办理未完成', data, f'<p>{h(error)}</p><pre>{h(json_text(error.details))}</pre>' if error.details else f'<p>{h(error)}</p>', error.status)
            except sqlite3.Error:
                data = {'error': '本次数据库操作未完成'}
                view = View('办理失败', data, '<p>本次数据库操作未完成，请重新查询值班状态。</p>', 500)
            wants_json = 'application/json' in self.headers.get('Accept', '')
            result = json_text(view.data) if wants_json else view.html()
            encoded = result.encode('utf-8')
            self.send_response(view.status)
            content_type = 'application/json' if wants_json else 'text/html'
            self.send_header('Content-Type', content_type + '; charset=utf-8')
            self.send_header('Content-Length', str(len(encoded)))
            self.end_headers()
            self.wfile.write(encoded)

    return ThreadingHTTPServer(('127.0.0.1', port), Handler)
