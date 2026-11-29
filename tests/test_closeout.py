from tests.support import TheatreCase


class CloseoutTests(TheatreCase):
    def setUp(self):
        super().setUp()
        self.fields = self.prepare()
        self.edition_id = self.issue(self.fields)['edition_id']
        self.key = {'show_id': 'evening', 'edition_id': self.edition_id}
        self.lamps = {side: self.start_lamp(side) for side in ('A', 'B')}
        self.tickets = {side: self.pickup(self.edition_id, side)['ticket'] for side in ('A', 'B')}
        self.a = self.evidence(self.lamps['A'], self.tickets['A'])
        self.b = self.evidence(self.lamps['B'], self.tickets['B'])

    def test_only_a_then_missing_a_and_b_off_separately(self):
        self.return_receipt(self.key, self.a[0])
        partial = self.post('/closeout/seal', self.key, status=409)
        self.assertEqual(partial['missing'], ['A:off', 'B:light', 'B:off'])
        self.return_receipt(self.key, self.b[0])
        self.return_receipt(self.key, self.b[1])
        partial = self.post('/closeout/seal', self.key, status=409)
        self.assertEqual(partial['missing'], ['A:off'])
        self.return_receipt(self.key, self.a[1])
        self.assertEqual(self.post('/closeout/seal', self.key)['stations']['A']['off'], self.a[1])

    def test_missing_b_display_then_duplicate_return_and_finish(self):
        for receipt in self.a:
            self.return_receipt(self.key, receipt)
        status = self.get('/closeout', self.key)
        self.assertEqual(status['missing'], ['B:light', 'B:off'])
        self.assertIn('欠项：乙亮、乙熄', self.get('/closeout', self.key, html=True))
        self.assertEqual(self.post('/closeout/seal', self.key, status=409)['missing'], ['B:light', 'B:off'])
        first = self.return_receipt(self.key, self.b[0])
        self.assertEqual(self.return_receipt(self.key, self.b[0]), first)
        self.assertEqual(first['missing'], ['B:off'])
        self.assertEqual(self.post('/closeout/seal', self.key, status=409)['missing'], ['B:off'])
        self.return_receipt(self.key, self.b[1])
        sealed = self.post('/closeout/seal', self.key)
        self.assertEqual(self.get('/reports', {'report_id': sealed['report_id']}), sealed)
        self.assertEqual(self.post('/closeout/seal', self.key), sealed)

    def test_evidence_can_arrive_off_first_and_operation_ids_are_local(self):
        self.assertEqual(self.a[0]['operation_id'], self.b[0]['operation_id'])
        for receipt in (self.b[1], self.a[1], self.a[0], self.b[0]):
            self.return_receipt(self.key, receipt)
        coverage = self.get('/closeout', self.key)
        self.assertEqual(coverage['received'], ['A:light', 'A:off', 'B:light', 'B:off'])
        self.assertEqual(len(coverage['receipts']), 4)
        report = self.post('/closeout/seal', self.key)
        for side in ('A', 'B'):
            item = report['stations'][side]
            self.assertEqual((item['light']['sequence'], item['off']['sequence'], item['off']['light_sequence']), (1, 2, 1))

    def test_conflicting_sequence_cannot_seal_even_when_all_slots_present(self):
        for receipt in (*self.a, self.b[0]):
            self.return_receipt(self.key, receipt)
        conflict = {**self.b[1], 'sequence': 5, 'light_sequence': 3}
        self.return_receipt(self.key, conflict)
        failed = self.post('/closeout/seal', self.key, status=409)
        self.assertEqual(failed['missing'], [])
        self.assertIn('B 台亮幕与熄幕原执不相接', failed['conflicts'])

    def test_other_show_and_other_edition_are_rejected_and_report_is_frozen(self):
        outside = self.issue(self.prepare('matinee'))['edition_id']
        outside_ticket = self.pickup(outside, 'B')['ticket']
        outside_evidence = self.evidence(self.lamps['B'], outside_ticket, 'matinee-')
        other_edition = self.issue(self.fields)['edition_id']
        other_ticket = self.pickup(other_edition, 'B')['ticket']
        other_evidence = self.evidence(self.lamps['B'], other_ticket, 'reissued-')
        for receipt in self.a:
            self.return_receipt(self.key, receipt)
        before = self.get('/closeout', self.key)
        for receipts in (outside_evidence, other_evidence):
            for receipt in receipts:
                self.assertEqual(receipt['gear'], self.b[0]['gear'])
                self.return_receipt(self.key, receipt, status=409)
        self.assertEqual(self.get('/closeout', self.key), before)
        self.assertEqual(self.post('/closeout/seal', self.key, status=409)['missing'], ['B:light', 'B:off'])
        for receipt in self.b:
            self.return_receipt(self.key, receipt)
        sealed = self.post('/closeout/seal', self.key)
        updated = self.reading('B', 2, 10)
        self.assertEqual(updated['readings'][-1]['brightness'], 10)
        self.control.close()
        self.start_control()
        result = self.get('/reports', {'report_id': sealed['report_id']})
        self.assertEqual(result, sealed)
        for side, evidence in (('A', self.a), ('B', self.b)):
            item = result['stations'][side]
            self.assertEqual(item['ticket'], self.tickets[side])
            self.assertEqual(item['reading'], self.tickets[side]['reading'])
            self.assertEqual((item['light'], item['off']), tuple(evidence))
            self.assertEqual(item['gear'], evidence[0]['gear'])
            self.assertLess(item['light']['sequence'], item['off']['sequence'])
        self.assertEqual(result['stations']['B']['reading']['brightness'], 9)

    def test_unknown_report(self):
        self.get('/reports', {'report_id': 'R99'}, status=404)
