import json

from tests.support import DeliveryQueue, TheatreCase
from theatre import DeskError


class ProjectionTests(TheatreCase):
    def setUp(self):
        super().setUp()
        edition = self.issue(self.prepare())['edition_id']
        self.a = self.pickup(edition, 'A')['ticket']
        self.b = self.pickup(edition, 'B')['ticket']
        self.lamp = self.start_lamp('A')

    def test_offline_actions_and_local_restart(self):
        other = self.start_lamp('B')
        self.load(self.lamp, self.a)
        self.load(other, self.b)
        self.control.close()
        self.lamp.close()
        self.lamp = self.start_lamp('A')
        a_lit = self.act(self.lamp, self.a, 'start', 'light')
        b_lit = self.act(other, self.b, 'start', 'light')
        self.assertEqual((a_lit['output']['gear'], b_lit['output']['gear']), (1, 2))
        self.lamp.close()
        self.lamp = self.start_lamp('A')
        live = self.call(self.lamp, 'GET', '/output', {'ticket_id': self.a['ticket_id']})
        self.assertEqual(live['output']['state'], 'lit')
        self.assertEqual(self.receipt(self.lamp, 'start')['receipt'], a_lit['receipt'])
        for lamp, ticket, gear in ((self.lamp, self.a, 1), (other, self.b, 2)):
            off = self.act(lamp, ticket, 'finish', 'off')
            self.assertEqual((off['output']['state'], off['output']['gear']), ('dark', None))
            self.assertEqual((off['receipt']['gear'], off['receipt']['sequence'], off['receipt']['light_sequence']), (gear, 2, 1))
            self.assertEqual(self.receipt(lamp, 'finish')['receipt'], off['receipt'])

    def test_uninstalled_early_off_and_same_number_conflict(self):
        self.act(self.lamp, self.a, 'start', 'light', status=409)
        self.load(self.lamp, self.a)
        self.act(self.lamp, self.a, 'finish', 'off', status=409)
        self.receipt(self.lamp, 'finish', status=404)
        lit = self.act(self.lamp, self.a, 'start', 'light')
        self.act(self.lamp, self.a, 'start', 'off', status=409)
        self.act(self.lamp, self.b, 'start', 'light', status=409)
        self.act(self.lamp, self.a, 'start-again', 'light', status=409)
        after = self.call(self.lamp, 'GET', '/output', {'ticket_id': self.a['ticket_id']})
        self.assertEqual(after['output'], lit['output'])
        self.assertEqual(lit['receipt']['sequence'], 1)

    def test_lost_light_reply_and_out_of_order_delivery(self):
        self.load(self.lamp, self.a)
        self.control.close()
        queue = DeliveryQueue()
        key = {'ticket_id': self.a['ticket_id']}
        start = {**key, 'operation_id': 'start', 'action': 'light'}
        finish = {**key, 'operation_id': 'finish', 'action': 'off'}
        queue.submit('finish', self.lamp, 'POST', '/action', finish)
        queue.submit('start', self.lamp, 'POST', '/action', start, form=True)
        self.assertIsNone(queue.deliver('start', drop_reply=True))
        original = self.receipt(self.lamp, 'start')['receipt']
        self.assertEqual((original['action'], original['sequence']), ('light', 1))
        status, off = queue.deliver('finish')
        self.assertEqual(status, 200)
        replay = self.call(self.lamp, 'POST', '/action', start)
        self.assertEqual(replay['receipt'], original)
        self.assertEqual(replay['output'], off['output'])
        self.assertEqual((replay['output']['state'], replay['output']['operation_count']), ('dark', 2))
        self.assertEqual(self.receipt(self.lamp, 'start')['receipt'], original)

    def test_unknown_receipt(self):
        self.receipt(self.lamp, 'absent', status=404)

    def test_wrong_station_then_correct_load_and_repeat_after_light(self):
        html = self.load(self.lamp, json.dumps(self.b), form=True, html=True, status=409)
        self.assertIn('此原单不属于本台', html)
        self.call(self.lamp, 'GET', '/output', {'ticket_id': self.b['ticket_id']}, status=409)
        loaded = self.load(self.lamp, json.dumps(self.a), form=True)
        self.assertEqual(loaded['output']['state'], 'ready')
        lit = self.act(self.lamp, self.a, 'start', 'light')
        self.assertEqual(self.load(self.lamp, self.a)['output'], lit['output'])
        self.assertEqual(self.receipt(self.lamp, 'start')['receipt'], lit['receipt'])

    def test_restart_cannot_rebind_station_identity(self):
        from projection.desk import run_projection_desk

        self.lamp.close()
        with self.assertRaises(DeskError) as error:
            run_projection_desk(self.dir / 'lamp-a.sqlite', 0, 'B', 'lamp-b')
        self.assertEqual(error.exception.status, 409)
        self.lamp = self.start_lamp('A')
        self.assertEqual(self.call(self.lamp, 'GET', '/')['station'], 'lamp-a')
