import json
from threading import Lock
import unittest
from budget_smoke import PROBE, REPO, check, row

class BudgetSmokeTest(unittest.TestCase):
    def metadata(self, attempt):
        return dict(GITHUB_REPOSITORY=REPO, GITHUB_RUN_ID='123',
                    GITHUB_RUN_ATTEMPT=str(attempt), GITHUB_SHA='b'*40)

    def test_metadata_and_zero_only(self):
        real = json.loads(row(self.metadata(2)))
        self.assertEqual((real['limit_microusd'], real['estimate_microusd'], real['run_attempt']), (0, 0, 2))
        with self.assertRaises(ValueError):
            row(dict(self.metadata(1), GITHUB_RUN_ID='1;DROP'))

    def test_one_winner_and_replay(self):
        lock = Lock()
        slots = set()
        def execute(query, env):
            if query == PROBE:
                return 'true'
            entry = json.loads(env['HAiKU_SMOKE_ROW'])
            with lock:
                slot = entry['slot']
                if slot in slots:
                    return 'INSERT 0 0'
                slots.add(slot)
                return 'INSERT 0 1'
        self.assertEqual(check(self.metadata(1), {}, execute), ['INSERT 0 0', 'INSERT 0 1'])
        self.assertEqual(check(self.metadata(2), {}, execute), ['INSERT 0 0'] * 2)

    def test_probe_fails_closed(self):
        with self.assertRaisesRegex(RuntimeError, 'permissions'):
            check(self.metadata(1), {}, lambda *_: 'false')
