from pathlib import Path
import sqlite3
import subprocess
import sys
import tempfile
import unittest

import durable_lane as lane

ARENA = '{"scenario":"scarcity-arena-v1"}'
CONTROL = '{"scenario":"offline-cap-control"}'
PROGRAM = str(Path(lane.__file__).resolve())
PYTHON = sys.executable


class DurableLaneTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.db = Path(tmp.name) / "offline.sqlite3"

    def start(self, raw):
        return subprocess.Popen([PYTHON, PROGRAM, str(self.db), raw],
                                stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)

    def collect(self, processes):
        output = []
        for proc in processes:
            out, err = proc.communicate(timeout=30)
            output.append((proc.returncode, out.strip(), err))
        return output

    def rows(self, sql):
        with lane.open_db(self.db) as db:
            return db.execute(sql).fetchall()

    def test_same_slot_eight_processes(self):
        lane.initialize(self.db, lane.CEILING * 2, lane.SLOTS)
        runs = self.collect([self.start(ARENA) for _ in range(8)])
        self.assertEqual(sorted(r[:2] for r in runs),
                         [(0, "already_claimed")] * 7 + [(0, "complete_mock")])
        self.assertEqual(self.rows("SELECT COUNT(*), SUM(ceiling) FROM claims"), [(1, lane.CEILING)])
        self.assertEqual(self.rows("SELECT COUNT(*) FROM journal"), [(98,)])

    def test_two_slots_compete_for_one_global_reservation(self):
        lane.initialize(self.db, lane.CEILING, lane.SLOTS)
        runs = self.collect([self.start(ARENA), self.start(CONTROL)])
        self.assertEqual(sorted(r[0] == 0 for r in runs), [False, True])
        self.assertIn("global cap exceeded", next(r[2] for r in runs if r[0]))
        self.assertEqual(self.rows("SELECT SUM(ceiling) FROM claims"), [(lane.CEILING,)])

    def test_no_retry_after_real_process_exit(self):
        lane.initialize(self.db, lane.CEILING, lane.SLOTS)
        crash = (
            "import os,sys,durable_lane as l; "
            "l.replay(sys.argv[1],sys.argv[2],lambda _:os._exit(73))"
        )
        result = subprocess.run([PYTHON, "-c", crash, str(self.db), ARENA],
                                cwd=Path(PROGRAM).parent, timeout=15)
        self.assertEqual(result.returncode, 73)
        self.assertEqual(self.collect([self.start(ARENA)])[0][:2], (0, "already_claimed"))
        self.assertEqual(self.rows("SELECT event FROM journal ORDER BY rowid"),
                         [("claimed",), ("started",)])

    def test_failed_claim_journal_rolls_back_without_calls(self):
        lane.initialize(self.db, lane.CEILING, lane.SLOTS)
        self.break_event("claimed")
        invoked = []
        with self.assertRaisesRegex(sqlite3.IntegrityError, "test journal failure"):
            lane.replay(self.db, ARENA, invoked.append)
        self.assertEqual(invoked, [])
        self.assertEqual(self.rows("SELECT COUNT(*) FROM claims"), [(0,)])

    def test_failed_case_journal_blocks_calls_and_keeps_claim(self):
        lane.initialize(self.db, lane.CEILING, lane.SLOTS)
        self.break_event("started")
        invoked = []
        with self.assertRaisesRegex(sqlite3.IntegrityError, "test journal failure"):
            lane.replay(self.db, ARENA, invoked.append)
        self.assertEqual(invoked, [])
        self.assertEqual(lane.replay(self.db, ARENA, invoked.append), "already_claimed")
        self.assertEqual(self.rows("SELECT event FROM journal"), [("claimed",)])

    def test_started_is_visible_to_a_separate_connection_before_each_mock(self):
        lane.initialize(self.db, lane.CEILING, lane.SLOTS)
        seen = []

        def observe(case):
            with lane.open_db(self.db) as other:
                self.assertEqual(other.execute(
                    "SELECT event FROM journal WHERE case_id=?", (case,)).fetchall(),
                    [("started",)])
            seen.append(case)

        self.assertEqual(lane.replay(self.db, ARENA, observe), "complete_mock")
        self.assertEqual(tuple(seen), lane.CASES)

    def test_configuration_and_reservation_are_immutable_to_normal_writes(self):
        lane.initialize(self.db, lane.CEILING, lane.SLOTS)
        self.assertEqual(lane.replay(self.db, ARENA, lambda case: None), "complete_mock")
        statements = (
            "UPDATE config SET cap=5000000", "DELETE FROM config",
            "UPDATE grants SET ceiling=1", "DELETE FROM grants",
            "UPDATE claims SET ceiling=1", "DELETE FROM claims",
            "DELETE FROM journal", "INSERT OR REPLACE INTO config VALUES(1,5000000)",
            "INSERT OR REPLACE INTO claims SELECT * FROM claims",
            "INSERT OR REPLACE INTO journal SELECT * FROM journal",
        )
        with lane.open_db(self.db) as db:
            for stmt in statements:
                with self.subTest(stmt=stmt), self.assertRaises(sqlite3.IntegrityError):
                    db.execute(stmt)
        with self.assertRaises(FileExistsError):
            lane.initialize(self.db, lane.CEILING * 2, lane.SLOTS)

    def test_request_cannot_supply_a_budget_revision_or_paused_plan(self):
        lane.initialize(self.db, lane.CEILING, lane.SLOTS)
        for raw in (ARENA + "\n", '{"scenario":"session-continuity-v1"}',
                    '{"scenario":"scarcity-arena-v1","ceiling":1}',
                    '{"scenario":"scarcity-arena-v1","scenario":"offline-cap-control"}'):
            with self.subTest(raw=raw), self.assertRaises(ValueError):
                lane.replay(self.db, raw, self.fail)
        self.assertEqual(self.rows("SELECT COUNT(*) FROM claims"), [(0,)])

    def test_no_exact_grant_means_no_claim(self):
        lane.initialize(self.db, lane.CEILING, ["offline-cap-control"])
        with self.assertRaisesRegex(ValueError, "missing exact grant"):
            lane.replay(self.db, ARENA, self.fail)
        self.assertEqual(self.rows("SELECT COUNT(*) FROM claims"), [(0,)])

    def break_event(self, event):
        with lane.open_db(self.db) as db:
            db.execute(f"""CREATE TRIGGER test_fail BEFORE INSERT ON journal
                WHEN NEW.event='{event}'
                BEGIN SELECT RAISE(ABORT,'test journal failure'); END""")


if __name__ == "__main__":
    unittest.main()
