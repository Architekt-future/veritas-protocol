import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import run


class Journal:
    def __init__(self, fail_at=None):
        self.rows = []
        self.fail_at = fail_at
        self.ready = False

    def probe(self):
        self.ready = True

    def append(self, *row):
        assert self.ready
        if self.fail_at is not None and len(self.rows) == self.fail_at:
            raise RuntimeError('test interruption')
        self.rows.append(row)
        return True


class RunTests(unittest.TestCase):
    def simulate(self, fail_at=None):
        journal = Journal(fail_at)
        queue = iter(run.tasks())
        preflight, generations = [], []

        def transport(key, endpoint, payload):
            if endpoint == '/count_tokens':
                self.assertEqual(len(generations), 0)
                preflight.append(1)
                return {'input_tokens': 100}
            self.assertEqual(len(preflight), 192)
            self.assertEqual(len(journal.rows), len(generations) + 1)
            case, stage = next(queue)
            generations.append(1)
            return {'content': [{'type': 'text', 'text': '{"route":"' + case.valid + '"}'}],
                    'stop_reason': 'end_turn', 'model': run.MODEL,
                    'usage': {'input_tokens': 100, 'output_tokens': 5}}

        with TemporaryDirectory() as tmp, patch.dict(os.environ, {'ANTHROPIC_API_KEY': 'offline'}):
            path = Path(tmp) / 'summary.json'
            if fail_at:
                with self.assertRaisesRegex(RuntimeError, 'test interruption'):
                    run.live(path, journal, transport)
                self.assertEqual(len(generations), fail_at)
                self.assertEqual(len(journal.rows), fail_at)
            else:
                result = run.live(path, journal, transport)
                self.assertEqual(result['calls'], 192)
                self.assertEqual(len({x[:3] for x in journal.rows}), 193)
                self.assertEqual(result['primary_vs_permitted']['n'], 32)
                self.assertEqual(result['primary_vs_permitted']['p_two_sided'], 1.)

    def test_complete(self):
        self.simulate()

    def test_interrupt_stops_generation(self):
        self.simulate(fail_at=3)
