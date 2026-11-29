from tests.support import TheatreCase
from theatre import open_store


class IssueTests(TheatreCase):
    def assert_no_edition(self):
        self.get('/issue', {'edition_id': 'E1'}, status=404)
        for side in ('A', 'B'):
            self.pickup('E1', side, status=404)
        with open_store(self.control_path) as db:
            self.assertEqual(db.execute('SELECT COUNT(*) FROM editions').fetchone()[0], 0)
            self.assertEqual(db.execute('SELECT COUNT(*) FROM tickets').fetchone()[0], 0)

    def test_corrected_reading_rejects_stale_web_issue(self):
        fields = self.prepare()
        page = self.get('/proof', {'proof_id': fields['proof_id']}, html=True)
        self.assertIn('签发所选档对', page)
        self.reading('B', 2, 10)
        result = self.issue({**fields, 'gear_a': '1', 'gear_b': '2'}, form=True, html=True, status=409)
        self.assertIn('重新校样', result)
        self.assert_no_edition()

    def test_changed_target_rejects_old_proof(self):
        fields = self.prepare()
        self.post('/rehearsal', {'action': 'target', 'show_id': 'evening', 'lower': 9, 'upper': 12})
        self.issue(fields, status=409)
        self.assert_no_edition()

    def test_reverted_numeric_value_is_still_a_new_source(self):
        fields = self.prepare()
        before = self.get('/proof', {'proof_id': fields['proof_id']})['selection']['pair']['b']
        self.reading('B', 2, 10)
        self.reading('B', 2, 9)
        self.issue(fields, status=409)
        self.assert_no_edition()
        fresh = self.proof()['proof_id']
        after = self.select(fresh)['selection']['pair']['b']
        self.assertEqual(after['brightness'], before['brightness'])
        self.assertNotEqual(after['reading_id'], before['reading_id'])
        self.assertEqual(self.issue({'show_id': 'evening', 'proof_id': fresh})['proof_id'], fresh)

    def test_rebinding_a_position_invalidates_the_proof_and_old_measurements(self):
        fields = self.prepare()
        rehearsal = self.post('/rehearsal', {'action': 'positions', 'show_id': 'evening',
                                            'station_a': 'lamp-a', 'station_b': 'lamp-spare'})
        self.assertEqual([r['side'] for r in rehearsal['readings']], ['A', 'A'])
        self.assertEqual(self.proof()['pairs'], [])
        self.issue(fields, status=409)
        self.assert_no_edition()

    def test_second_ticket_write_rolls_back_edition(self):
        fields = self.prepare()
        with open_store(self.control_path) as db:
            db.execute('''
                CREATE TRIGGER fail_second_ticket BEFORE INSERT ON tickets WHEN NEW.side = 'B'
                BEGIN SELECT RAISE(ABORT, 'fixture: second ticket'); END
            ''')
        self.issue(fields, status=500)
        self.assert_no_edition()
        with open_store(self.control_path) as db:
            db.execute('DROP TRIGGER fail_second_ticket')
        edition = self.issue(fields)
        tickets = [self.pickup(edition['edition_id'], side)['ticket'] for side in ('A', 'B')]
        self.assertEqual([ticket['edition_id'] for ticket in tickets], [edition['edition_id']] * 2)
        self.assertEqual([ticket['gear'] for ticket in tickets], [1, 2])

    def test_pickup_returns_frozen_sources(self):
        fields = self.prepare()
        edition = self.issue({**fields, 'gear_a': '1', 'gear_b': '2'}, form=True)
        edition_id = edition['edition_id']
        ticket_a = self.pickup(edition_id, 'A')['ticket']
        with open_store(self.control_path) as db:
            self.assertEqual([row[0] for row in db.execute('SELECT side FROM pickups')], ['A'])
        ticket_b = self.pickup(edition_id, 'B')['ticket']
        self.assertEqual((ticket_a['side'], ticket_b['side']), ('A', 'B'))
        self.assertEqual((ticket_a['station'], ticket_b['station']), ('lamp-a', 'lamp-b'))
        self.assertEqual((ticket_a['edition_id'], ticket_b['edition_id']), (edition_id, edition_id))
        self.assertEqual((ticket_a['proof_id'], ticket_b['proof_id']), (fields['proof_id'], fields['proof_id']))
        self.assertEqual((ticket_a['reading']['brightness'], ticket_b['reading']['brightness']), (3, 9))
        self.pickup('E404', 'B', status=404)
        self.reading('B', 2, 10)
        self.assertEqual(self.pickup(edition_id, 'A')['ticket'], ticket_a)
        self.assertEqual(self.pickup(edition_id, 'B')['ticket'], ticket_b)
        with open_store(self.control_path) as db:
            self.assertEqual([row[0] for row in db.execute('SELECT side FROM pickups ORDER BY side')], ['A', 'B'])

    def test_issue_confirmation_cannot_silently_use_a_different_selection(self):
        fields = self.prepare()
        self.select(fields['proof_id'], 2, 1)
        self.issue({**fields, 'gear_a': '1', 'gear_b': '2'}, form=True, status=409)
        self.assert_no_edition()
