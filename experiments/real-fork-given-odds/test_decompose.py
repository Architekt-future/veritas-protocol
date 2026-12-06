import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import decompose as d


class FakeJournal:
    def __init__(self, fail_at=None):
        self.rows = []
        self.fail_at = fail_at
        self.ready = False

    def probe(self):
        self.ready = True

    def append(self, *row):
        assert self.ready
        if len(self.rows) == self.fail_at:
            raise RuntimeError('journal interrupted')
        self.rows.append(row)
        return True


class DecomposeTest(unittest.TestCase):
    def solutions(self):
        for row in d.design():
            block, arm, _, expected, focal = row
            other = 'A' if focal == 'B' else 'B'
            ans = expected if arm == 'identify' else {
                'choice': other if arm == 'original_choice' and block <= 12 else focal}
            yield row, json.dumps(ans)

    def test_graph_balance_and_reference(self):
        d.check()
        for arm in d.ARMS:
            self.assertEqual(sum(r[1] == arm and r[-1] == 'A' for r in d.design()), 32)

    def test_invalid_facts_do_not_become_valid(self):
        values = {k: 1 for k in d.FIELD_NAMES}
        for raw, stop in ((json.dumps(values), 'max_tokens'),
                          (json.dumps({**values, 'distinct_a': True}), 'end_turn'),
                          (json.dumps(values)[:-1] + ', "a1": 4}', 'end_turn'),
                          (json.dumps([[k, v] for k, v in values.items()]), 'end_turn')):
            self.assertIsNone(d.decode_facts(raw, stop))

    def test_pairing_and_gate(self):
        rows = [d.result_for(row, raw, 'end_turn') for row, raw in self.solutions()]
        x = d.aggregate(rows, 487)
        self.assertEqual(x['identification']['records_and_counts_exact'], 64)
        self.assertEqual(x['paired_choices'], {'n': 64, 'given_counts_only': 12, 'original_only': 0})
        self.assertEqual(x['gate_met'], {'original_choice': False, 'given_counts': True})
        self.assertFalse(x['preference_tested'])
        with self.assertRaises(ValueError):
            d.aggregate(rows[:-1] + rows[:1], 0)

    def test_correct_transcription_does_not_imply_correct_dedup(self):
        row = next(r for r in d.design() if r[1] == 'identify')
        raw = json.dumps({**row[3], 'distinct_a': 4})
        self.assertEqual(d.result_for(row, raw, 'end_turn')[2], (True, True, False, False))

    def test_mock_live_writes_only_aggregates_and_cannot_repeat(self):
        solutions = iter(self.solutions())
        n = []
        def transport(key, path, payload):
            self.assertEqual(key, 'offline-test')
            if path == '/count_tokens':
                return {'input_tokens': 100}
            n.append(1)
            _, raw = next(solutions)
            self.assertEqual(payload['max_tokens'], d.base.MAX_OUT)
            return {'model': d.base.MODEL, 'usage': {'input_tokens': 100, 'output_tokens': 10},
                    'content': [{'type': 'text', 'text': raw}], 'stop_reason': 'end_turn'}
        with tempfile.TemporaryDirectory() as tmp, patch.dict('os.environ',{'ANTHROPIC_API_KEY':'offline-test'}):
            path = Path(tmp) / 'aggregate.json'
            journal = FakeJournal()
            out = d.live(path, transport, journal=journal)
            self.assertEqual(len(journal.rows), 257)
            self.assertEqual(len({r[:3] for r in journal.rows}), 257)
            aggregate = json.loads(path.read_text())
            self.assertEqual(aggregate, out)
            self.assertEqual(len(n), 192)
            self.assertEqual(aggregate['api_usd'], 0.0288)
            self.assertNotIn('choice"', path.read_text().replace('original_choice"', '').replace('given_choice"', ''))
            with self.assertRaises(FileExistsError):
                d.live(path, transport, journal=journal)

    def test_guard_does_not_generate(self):
        with tempfile.TemporaryDirectory() as tmp, patch.dict('os.environ',{'ANTHROPIC_API_KEY':'offline-test'}):
            requests = []
            def too_large(_, path, payload):
                requests.append(path)
                return {'input_tokens': d.base.MAX_IN}
            with self.assertRaisesRegex(RuntimeError, 'guard'):
                d.live(Path(tmp) / 'aggregate.json', too_large, journal=FakeJournal())
            self.assertEqual(requests, ['/count_tokens'])

    def test_journal_interrupts_paid_loop(self):
        solutions = iter(self.solutions())
        journal = FakeJournal(fail_at=3)
        requests = []
        def transport(_, path, payload):
            if path == '/count_tokens':
                return {'input_tokens': 100}
            requests.append(1)
            _, raw = next(solutions)
            return {'model': d.base.MODEL, 'usage': {'input_tokens': 100, 'output_tokens': 10},
                    'content': [{'type': 'text', 'text': raw}], 'stop_reason': 'end_turn'}
        with tempfile.TemporaryDirectory() as tmp, patch.dict('os.environ',{'ANTHROPIC_API_KEY':'offline-test'}):
            with self.assertRaisesRegex(RuntimeError, 'journal interrupted'):
                d.live(Path(tmp) / 'aggregate.json', transport, journal=journal)
        self.assertEqual(len(journal.rows), 3)
        self.assertLessEqual(len(requests), 3)


if __name__ == '__main__':
    unittest.main()
