from tests.support import TheatreCase


class ProofTests(TheatreCase):
    def test_closed_interval_and_order(self):
        self.register()
        for side, gear, value in (('B', 2, 9), ('A', 2, 4), ('B', 1, 4), ('A', 1, 3)):
            self.reading(side, gear, value)
        expected = [(1, 2, 12), (2, 1, 8)]
        first = self.proof()
        for proof in (first, self.proof(), self.get('/proof', {'proof_id': first['proof_id']})):
            self.assertEqual([(p['a']['gear'], p['b']['gear'], p['total']) for p in proof['pairs']], expected)
            self.assertEqual([(p['a']['brightness'], p['b']['brightness']) for p in proof['pairs']], [(3, 9), (4, 4)])
        page = self.get('/proof', {'proof_id': first['proof_id']}, html=True)
        self.assertLess(page.index('合光 12 格'), page.index('合光 8 格'))

    def test_invalid_input_preserves_rehearsal(self):
        self.register()
        before = self.reading('A', 1, 3)
        invalid = (
            {'action': 'target', 'lower': 12, 'upper': 8},
            {'action': 'target', 'lower': 8.5, 'upper': 12},
            {'action': 'positions', 'station_a': 'same', 'station_b': 'same'},
            {'action': 'reading', 'side': 'C', 'gear': 1, 'brightness': 3},
            {'action': 'reading', 'side': 'A', 'gear': 1, 'brightness': '4'},
            {'action': 'reading', 'side': 'A', 'gear': 1, 'brightness': True},
            {'action': 'reading', 'side': 'A', 'gear': '1.5', 'brightness': '4'},
        )
        for index, fields in enumerate(invalid):
            with self.subTest(fields=fields):
                self.post('/rehearsal', {**fields, 'show_id': 'evening'}, status=422, form=index == 6)
                self.assertEqual(self.get('/rehearsal', {'show_id': 'evening'}), before)
        self.post('/rehearsal', {'action': 'register', 'show_id': 'bad', 'station_a': 'lamp-a',
                                 'station_b': 'lamp-b', 'lower': 12, 'upper': 8}, status=422)
        self.get('/rehearsal', {'show_id': 'bad'}, status=404)

    def test_same_gear_keeps_sources_and_forged_pair_does_not_replace_selection(self):
        self.register()
        input_a = self.reading('A', 9, 3)['readings'][0]
        input_b = self.reading('B', 9, 5)['readings'][1]
        proof = self.proof()
        expected = {'a': input_a, 'b': input_b, 'total': 8}
        self.assertNotEqual(input_a['reading_id'], input_b['reading_id'])
        self.assertEqual(proof['pairs'], [expected])
        result = self.select(proof['proof_id'], '9', '9', form=True)
        self.assertEqual(result['selection']['pair'], expected)
        self.select(proof['proof_id'], 9, 10, status=422)
        self.assertEqual(self.get('/proof', {'proof_id': proof['proof_id']})['selection'], result['selection'])

    def test_measured_zero_and_missing_reading(self):
        self.register()
        missing = self.proof()
        self.assertEqual(missing['pairs'], [])
        self.reading('B', 1, 8)
        self.assertEqual(self.proof()['pairs'], [])
        real_zero = self.reading('A', 1, 0)['readings'][0]
        proof = self.proof()
        self.assertEqual(len(proof['pairs']), 1)
        self.assertEqual(proof['pairs'][0]['a'], real_zero)
        self.assertEqual((proof['pairs'][0]['a']['brightness'], proof['pairs'][0]['total']), (0, 8))
        selection = self.select(proof['proof_id'], 1, 1)['selection']
        self.assertEqual(selection['pair']['a']['reading_id'], real_zero['reading_id'])
        self.select(proof['proof_id'], 2, 1, status=422)

    def test_empty_proof_cannot_be_selected(self):
        self.register()
        self.reading('A', 1, 3)
        self.reading('B', 1, 4)
        proof = self.proof()
        self.assertEqual(proof['pairs'], [])
        self.assertIn('无可发校样', self.get('/proof', {'proof_id': proof['proof_id']}, html=True))
        self.select(proof['proof_id'], 1, 1, status=422)
        self.assertIsNone(self.get('/proof', {'proof_id': proof['proof_id']})['selection'])
