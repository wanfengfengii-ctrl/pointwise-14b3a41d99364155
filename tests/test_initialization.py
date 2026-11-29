from issue.main import initialize_demo
from tests.support import TheatreCase
from theatre import DeskError, open_store


class InitializationTests(TheatreCase):
    def seed(self):
        with open_store(self.control_path) as db:
            return initialize_demo(db)

    def test_repeat_demo_keeps_current_changes_and_closed_show(self):
        self.assertEqual(self.seed(), {'sample_id': 'fixed-evening', 'show_id': 'evening', 'imported': True})
        fields = self.get('/rehearsal', {'show_id': 'evening'})
        self.assertEqual([r['brightness'] for r in fields['readings']], [3, 4, 4, 9])
        proof_id = self.proof()['proof_id']
        self.select(proof_id)
        edition_id = self.issue({'show_id': 'evening', 'proof_id': proof_id})['edition_id']
        key = {'show_id': 'evening', 'edition_id': edition_id}
        for side in ('A', 'B'):
            ticket = self.pickup(edition_id, side)['ticket']
            for receipt in self.evidence(self.start_lamp(side), ticket):
                self.return_receipt(key, receipt)
        sealed = self.post('/closeout/seal', key)
        self.reading('B', 2, 10)
        updated = self.post('/rehearsal', {'action': 'target', 'show_id': 'evening', 'lower': 9, 'upper': 13})
        self.assertEqual((updated['target']['lower'], updated['readings'][-1]['brightness']), (9, 10))
        self.assertFalse(self.seed()['imported'])
        self.assertEqual(self.get('/rehearsal', {'show_id': 'evening'}), updated)
        self.assertEqual(self.get('/reports', {'report_id': sealed['report_id']}), sealed)
        a = self.start_lamp('A')
        original = sealed['stations']['A']['off']
        self.assertEqual(self.receipt(a, original['operation_id'])['receipt'], original)

    def test_seed_does_not_stamp_a_user_registered_show(self):
        existing = self.register(lower=4, upper=6)
        with self.assertRaises(DeskError) as error:
            self.seed()
        self.assertEqual(error.exception.status, 409)
        self.assertEqual(self.get('/rehearsal', {'show_id': 'evening'}), existing)
        with open_store(self.control_path) as db:
            self.assertEqual(db.execute('SELECT COUNT(*) FROM imported_samples').fetchone()[0], 0)
