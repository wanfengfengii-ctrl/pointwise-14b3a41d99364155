import json
import tempfile
import threading
import unittest
from pathlib import Path
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from issue.main import run_control_desk
from projection.desk import run_projection_desk


class Endpoint:
    def __init__(self, server):
        self.server = server
        self.root = f'http://127.0.0.1:{server.server_port}'
        self.thread = threading.Thread(target=server.serve_forever, kwargs={'poll_interval': 0.02}, daemon=True)
        self.thread.start()

    def close(self):
        if self.server is not None:
            server, self.server = self.server, None
            server.shutdown()
            server.server_close()
            self.thread.join()

    def request(self, method, path, fields=None, *, form=False, html=False):
        headers = {'Accept': 'text/html' if html else 'application/json'}
        body = None
        if method == 'GET' and fields:
            path += '?' + urlencode(fields)
        elif method == 'POST':
            if form:
                headers['Content-Type'] = 'application/x-www-form-urlencoded'
                body = urlencode(fields or {}).encode('utf-8')
            else:
                headers['Content-Type'] = 'application/json'
                body = json.dumps(fields or {}).encode('utf-8')
        request = Request(self.root + path, data=body, headers=headers, method=method)
        try:
            with urlopen(request, timeout=5) as reply:
                status, raw = reply.status, reply.read().decode('utf-8')
        except HTTPError as reply:
            with reply:
                status, raw = reply.code, reply.read().decode('utf-8')
        return status, raw if html else json.loads(raw)


class DeliveryQueue:
    """Queue real requests, then select delivery order and whether each reply reaches the caller."""

    def __init__(self):
        self.pending = {}

    def submit(self, label, target, method, path, fields, **options):
        if label in self.pending:
            raise ValueError(f'delivery label already queued: {label}')
        self.pending[label] = (target, method, path, dict(fields), options)

    def deliver(self, label, *, drop_reply=False):
        target, method, path, fields, options = self.pending.pop(label)
        result = target.request(method, path, fields, **options)
        return None if drop_reply else result


class TheatreCase(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.dir = Path(directory.name)
        self.control_path = self.dir / 'control.sqlite'
        self.start_control()

    def start_control(self):
        self.control = Endpoint(run_control_desk(self.control_path, 0))
        self.addCleanup(self.control.close)
        return self.control

    def start_lamp(self, side):
        station = f'lamp-{side.lower()}'
        endpoint = Endpoint(run_projection_desk(self.dir / f'{station}.sqlite', 0, side, station))
        self.addCleanup(endpoint.close)
        return endpoint

    def call(self, endpoint, method, path, fields=None, *, status=200, **options):
        observed, body = endpoint.request(method, path, fields, **options)
        self.assertEqual(observed, status, body)
        return body

    def post(self, path, fields, **options):
        return self.call(self.control, 'POST', path, fields, **options)

    def get(self, path, fields=None, **options):
        return self.call(self.control, 'GET', path, fields, **options)

    def register(self, show='evening', lower=8, upper=12):
        return self.post('/rehearsal', {'action': 'register', 'show_id': show, 'lower': lower, 'upper': upper,
                                        'station_a': 'lamp-a', 'station_b': 'lamp-b'})

    def reading(self, side, gear, brightness, show='evening', **options):
        return self.post('/rehearsal', {'action': 'reading', 'show_id': show, 'side': side,
                                       'gear': gear, 'brightness': brightness}, **options)

    def proof(self, show='evening'):
        return self.post('/proof', {'show_id': show})

    def select(self, proof_id, gear_a=1, gear_b=2, **options):
        return self.post('/proof/select', {'proof_id': proof_id, 'gear_a': gear_a, 'gear_b': gear_b}, **options)

    def prepare(self, show='evening'):
        self.register(show)
        for side, gear, value in (('A', 1, 3), ('A', 2, 4), ('B', 1, 4), ('B', 2, 9)):
            self.reading(side, gear, value, show)
        proof = self.proof(show)
        self.select(proof['proof_id'])
        return {'show_id': show, 'proof_id': proof['proof_id']}

    def issue(self, fields, **options):
        return self.post('/issue', fields, **options)

    def pickup(self, edition_id, side, **options):
        return self.post('/issue/ticket', {'edition_id': edition_id, 'side': side}, **options)

    def load(self, lamp, ticket, **options):
        return self.call(lamp, 'POST', '/load', {'ticket': ticket}, **options)

    def act(self, lamp, ticket, operation_id, action, **options):
        return self.call(lamp, 'POST', '/action', {'ticket_id': ticket['ticket_id'],
                                                  'operation_id': operation_id, 'action': action}, **options)

    def receipt(self, lamp, operation_id, **options):
        return self.call(lamp, 'GET', '/receipt', {'operation_id': operation_id}, **options)

    def evidence(self, lamp, ticket, prefix=''):
        self.load(lamp, ticket)
        self.act(lamp, ticket, prefix + 'start', 'light')
        self.act(lamp, ticket, prefix + 'finish', 'off')
        return [self.receipt(lamp, prefix + suffix)['receipt'] for suffix in ('start', 'finish')]

    def return_receipt(self, key, receipt, **options):
        return self.post('/closeout/return', {**key, 'receipt': receipt}, **options)
