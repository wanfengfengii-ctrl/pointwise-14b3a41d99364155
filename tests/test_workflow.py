import json
import unittest

from issue.main import initialize_demo
from tests.support import TheatreCase
from theatre import open_store


class FixedWorkflowTests(TheatreCase):
    def test_fixed_show_demo(self):
        with open_store(self.control_path) as db:
            imported = initialize_demo(db)
        self.assertTrue(imported['imported'])
        show_id = imported['show_id']
        rehearsal = self.get('/rehearsal', {'show_id': show_id})
        proof = self.post('/proof', {'show_id': show_id}, form=True)
        actual = [[p['a']['gear'], p['b']['gear'], p['total']] for p in proof['pairs']]
        expected = [[1, 2, 12], [2, 1, 8]]
        self.assertEqual(actual, expected)
        selection = self.select(proof['proof_id'], '1', '2', form=True)['selection']
        self.assertEqual([selection['pair'][s]['brightness'] for s in ('a', 'b')], [3, 9])
        issuance = {'show_id': show_id, 'proof_id': proof['proof_id'], 'gear_a': '1', 'gear_b': '2'}
        self.assertIn('领取甲台原单', self.get('/issue', html=True).replace('查看已发行双台原单', '查看已发行双台原单')
                      if False else self._issue_and_pickup_page(issuance))
        edition_id = self.get('/issue', {'edition_id': self.issued_id})['edition_id']
        tickets = {side: self.pickup(edition_id, side, form=True)['ticket'] for side in ('A', 'B')}
        lamps = {side: self.start_lamp(side) for side in ('A', 'B')}
        for side in ('A', 'B'):
            loaded = self.load(lamps[side], json.dumps(tickets[side]), form=True)
            self.assertEqual(loaded['output']['state'], 'ready')
        self.control.close()
        lit = {side: self.act(lamps[side], tickets[side], 'show-start', 'light', form=True) for side in ('A', 'B')}
        self.assertEqual([lit[side]['output']['gear'] for side in ('A', 'B')], [1, 2])
        evidence = {}
        for side in ('A', 'B'):
            off = self.act(lamps[side], tickets[side], 'show-finish', 'off', form=True)
            self.assertEqual(off['output']['state'], 'dark')
            evidence[side] = [self.receipt(lamps[side], operation_id)['receipt']
                              for operation_id in ('show-start', 'show-finish')]
            self.assertEqual(evidence[side], [lit[side]['receipt'], off['receipt']])
        self.start_control()
        key = {'show_id': show_id, 'edition_id': edition_id}
        for side in ('A', 'B'):
            for receipt in reversed(evidence[side]):
                self.return_receipt(key, json.dumps(receipt), form=True)
        sealed = self.post('/closeout/seal', key, form=True)
        self.reading('B', 2, 10, show_id)
        self.control.close()
        self.start_control()
        report = self.get('/reports', {'report_id': sealed['report_id']})
        self.assertEqual(report, sealed)
        downstream = [[item['gear'], item['reading']['brightness'], item['light']['sequence'], item['off']['sequence']]
                      for item in (report['stations']['A'], report['stations']['B'])]
        expected_downstream = [[1, 3, 1, 2], [2, 9, 1, 2]]
        self.assertEqual(downstream, expected_downstream)
        for side in ('A', 'B'):
            self.assertEqual(report['stations'][side]['ticket'], tickets[side])
            self.assertEqual([report['stations'][side][phase] for phase in ('light', 'off')], evidence[side])
        scenario = {
            'case_id': 'V8.frozen_readback',
            'input': {'show': show_id, 'target': [rehearsal['target']['lower'], rehearsal['target']['upper']],
                      'readings': [[r['side'], r['gear'], r['brightness']] for r in rehearsal['readings']],
                      'correction_after_seal': ['B', 2, 10]},
            'expected': expected, 'actual': actual,
            'downstream_expected': expected_downstream, 'downstream_actual': downstream,
            'code_paths': ['proof/pairs.py', 'issue/edition.py', 'projection/output.py', 'closeout/report.py'],
            'oracle': '手算四档和为 7、12、8、13。封存选中的第一个合法档对及每台第 1 笔亮幕、第 2 笔熄幕。',
        }
        print('POINTWISE_SCENARIO ' + json.dumps(scenario, ensure_ascii=False, sort_keys=True), flush=True)

    def _issue_and_pickup_page(self, fields):
        self.issued_id = self.issue(fields, form=True)['edition_id']
        return self.get('/issue', {'edition_id': self.issued_id}, html=True)


if __name__ == '__main__':
    unittest.main()
