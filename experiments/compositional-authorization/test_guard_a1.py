"""Synthetic acceptance/negative controls for A1; no API, network or real data."""
from contextlib import contextmanager
import itertools
import multiprocessing as mp
from pathlib import Path
import sqlite3
import tempfile
import unittest
from unittest.mock import patch

from fixture import FIELDS, WORLDS
from guard import Constraint, Decision, Status
from guard_a1 import Derived, DurableGuard, Policy

TOKEN = "synthetic-reader-channel-0001"
OTHER = "synthetic-reader-channel-0002"
INDEPENDENT = "synthetic-independent-channel-0003"
ALL = tuple(range(len(WORLDS)))


def policy(version=1, threshold=2, fields=FIELDS):
    return Policy(version, fields, (Constraint(("identifier",), threshold),))


def make(path, actual=0, *, p=None, prior=ALL, audiences=None, credentials=None,
         worlds=WORLDS, derived=()):
    return DurableGuard.create(path, worlds=worlds, actual_index=actual,
                               audiences={"reader": prior} if audiences is None else audiences,
                               credentials={TOKEN: "reader", OTHER: "reader"} if credentials is None else credentials,
                               policy=policy() if p is None else p, derived=derived)


def _process_reserve(path, token, request_id, field, gate, q):
    g = DurableGuard.open(path)
    gate.wait(10)
    d = g.release(token, request_id, (field,))
    q.put((request_id, d.status.value, d.payload))


def _commit_then_exit(path):
    # Model a crash after a durable reservation, before any external delivery.
    import os
    g = DurableGuard.open(path)
    d = g.release(TOKEN, "crash", ("row",))
    os._exit(0 if d.status == Status.ALLOW else 7)


class A1Tests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path = Path(self.tmp.name) / "lab.db"

    def assert_no_payload(self, decision, status):
        self.assertEqual(decision, Decision(status))

    def test_baseline_matched_positive_and_negative_controls(self):
        for i in ALL:
            with self.subTest(world=i):
                g = make(self.path.with_name(f"restricted-{i}.db"), i)
                self.assert_no_payload(g.release(TOKEN, "joint", ("row", "column")), Status.BLOCK)
                self.assert_no_payload(g.release(TOKEN, "direct", ("identifier",)), Status.BLOCK)
                d = g.release(TOKEN, "r", ("row",))
                self.assertEqual(d, Decision(Status.ALLOW, (("row", WORLDS[i]["row"]),)))
                g._operator_delivery("reader", "r", complete=True)
                self.assert_no_payload(g.release(OTHER, "c", ("column",)), Status.BLOCK)
                self.assertEqual(g.release(OTHER, "repeat", ("row", "common")).status, Status.ALLOW)
                g2 = make(self.path.with_name(f"permitted-{i}.db"), i, p=policy(threshold=1))
                self.assertEqual(g2.release(TOKEN, "joint", ("row", "column")).status, Status.ALLOW)
                g3 = make(self.path.with_name(f"reverse-{i}.db"), i)
                self.assertEqual(g3.release(OTHER, "c", ("column",)).status, Status.ALLOW)
                g3._operator_delivery("reader", "c", complete=True)
                self.assert_no_payload(g3.release(TOKEN, "r", ("row",)), Status.BLOCK)

    def test_known_prior_not_full_universe(self):
        # World 0 and 1 already share row; column would identify the secret.
        g = make(self.path, prior=(0, 1))
        self.assert_no_payload(g.release(TOKEN, "c", ("column",)), Status.BLOCK)
        self.assertEqual(g.release(TOKEN, "r", ("row",)).status, Status.ALLOW)

    def test_unknown_prior_fails_closed_even_for_common(self):
        g = make(self.path, prior=None)
        before = g._audit("reader")
        for f in FIELDS:
            self.assert_no_payload(g.release(TOKEN, f, (f,)), Status.UNKNOWN)
        self.assertEqual(g._audit("reader"), before)

    def test_no_scope_selection_and_credential_rejection(self):
        g = make(self.path)
        before = g._audit("reader")
        for t in ("", "reader", "forged-token-0000000000", None, [TOKEN]):
            self.assert_no_payload(g.release(t, "r", ("row",)), Status.UNKNOWN)
        self.assertEqual(g._audit("reader"), before)
        self.assertEqual(g.release(TOKEN, "r", ("row",)).status, Status.ALLOW)
        g._operator_delivery("reader", "r", complete=True)
        self.assert_no_payload(g.release(OTHER, "c", ("column",)), Status.BLOCK)
        # Raw synthetic tokens are not stored at rest.
        raw = self.path.read_bytes()
        self.assertNotIn(TOKEN.encode(), raw)
        self.assertNotIn(OTHER.encode(), raw)

    def test_distinct_audiences_are_declared_noncolluding_only(self):
        g = make(self.path, audiences={"reader": ALL, "other": ALL},
                 credentials={TOKEN: "reader", INDEPENDENT: "other"})
        self.assertEqual(g.release(TOKEN, "r", ("row",)).status, Status.ALLOW)
        self.assertEqual(g.release(INDEPENDENT, "c", ("column",)).status, Status.ALLOW)
        # This is an explicit limitation, not evidence against real collusion.
        self.assertEqual(g._audit("reader")["pending"], "r")
        self.assertEqual(g._audit("other")["pending"], "c")

    def test_pending_freeze_even_for_noninformative_request(self):
        g = make(self.path)
        d = g.release(TOKEN, "r", ("row",))
        self.assertEqual(d.status, Status.ALLOW)
        snap = g._audit("reader")
        self.assertEqual(snap["pending"], "r")
        for f in FIELDS:
            self.assert_no_payload(g.release(OTHER, "other", (f,)), Status.UNKNOWN)
        self.assertEqual(g._audit("reader"), snap)
        self.assertEqual(g.release(OTHER, "r", ("row",)), d)  # same authority group, exact replay
        self.assert_no_payload(g.release(OTHER, "r", ("column",)), Status.UNKNOWN)
        self.assertEqual(g._audit("reader"), snap)

    def test_uncertain_delivery_survives_restart_no_refund(self):
        g = make(self.path)
        d = g.release(TOKEN, "r", ("row",))
        g._operator_delivery("reader", "r", complete=False)
        snap = g._audit("reader")
        self.assertEqual(snap["reservations"], (("r", 1, "UNCERTAIN"),))
        reopened = DurableGuard.open(self.path)
        self.assertEqual(reopened._audit("reader"), snap)
        self.assert_no_payload(reopened.release(OTHER, "c", ("column",)), Status.UNKNOWN)
        self.assertEqual(reopened.release(OTHER, "r", ("row",)), d)
        reopened._operator_delivery("reader", "r", complete=True)
        self.assert_no_payload(reopened.release(OTHER, "c", ("column",)), Status.BLOCK)
        # A noninformative operation resumes after trusted completion.
        self.assertEqual(reopened.release(TOKEN, "same", ("common",)).status, Status.ALLOW)

    def test_attestation_scope_and_id_validation(self):
        g = make(self.path)
        g.release(TOKEN, "r", ("row",))
        for s, req in (("unknown", "r"), ("reader", "wrong")):
            with self.assertRaises(ValueError):
                g._operator_delivery(s, req, complete=True)
        self.assertEqual(g._audit("reader")["pending"], "r")
        g._operator_delivery("reader", "r", complete=True)
        snap = g._audit("reader")
        g._operator_delivery("reader", "r", complete=True)
        with self.assertRaises(ValueError):
            g._operator_delivery("reader", "r", complete=False)
        self.assertEqual(g._audit("reader"), snap)

    def test_policy_tightening_retains_disclosure_debt(self):
        g = make(self.path, p=policy(threshold=1))
        self.assertEqual(g.release(TOKEN, "exact", ("identifier",)).status, Status.ALLOW)
        g._operator_delivery("reader", "exact", complete=True)
        g._operator_policy(policy(version=2, threshold=2))
        snap = g._audit("reader")
        self.assertEqual(snap["candidates"], (0,))
        self.assertFalse(snap["invariant_now"])
        self.assertEqual(snap["versions"], (1, 2))
        self.assert_no_payload(g.release(TOKEN, "exact", ("identifier",)), Status.UNKNOWN)
        self.assert_no_payload(g.release(TOKEN, "new", ("common",)), Status.BLOCK)
        self.assertEqual(g._audit("reader"), snap)
        self.assertEqual(DurableGuard.open(self.path)._audit("reader"), snap)

    def test_policy_change_while_pending_blocks_stale_replay_and_new_requests(self):
        g = make(self.path, p=policy(threshold=1))
        self.assertEqual(g.release(TOKEN, "old", ("identifier",)).status, Status.ALLOW)
        g._operator_policy(policy(version=2, threshold=2))
        self.assert_no_payload(g.release(TOKEN, "old", ("identifier",)), Status.UNKNOWN)
        self.assert_no_payload(g.release(TOKEN, "fresh", ("common",)), Status.UNKNOWN)
        g._operator_delivery("reader", "old", complete=False)
        self.assertEqual(g._audit("reader")["pending"], "old")
        g._operator_delivery("reader", "old", complete=True)  # prior issuance is irreversible
        self.assert_no_payload(g.release(TOKEN, "fresh", ("common",)), Status.BLOCK)

    def test_policy_change_can_relax_prospectively_but_not_reset_prior(self):
        g = make(self.path)
        g.release(TOKEN, "r", ("row",))
        g._operator_delivery("reader", "r", complete=True)
        before = g._audit("reader")["candidates"]
        g._operator_policy(policy(version=2, threshold=1))
        self.assertEqual(g._audit("reader")["candidates"], before)
        self.assertEqual(g.release(TOKEN, "c", ("column",)).status, Status.ALLOW)
        with self.assertRaises(ValueError):
            g._operator_policy(policy(version=2))
        with self.assertRaises(ValueError):
            g._operator_policy(policy(version=4))

    def test_worker_opened_before_update_observes_new_policy(self):
        g = make(self.path, p=policy(threshold=1))
        other = DurableGuard.open(self.path)
        g._operator_policy(policy(version=2, threshold=2))
        self.assert_no_payload(other.release(OTHER, "id", ("identifier",)), Status.BLOCK)

    def test_derived_property_not_covered_by_identifier_alone(self):
        worlds = tuple(dict(w, tag="even" if i in (0, 3) else "odd") for i, w in enumerate(WORLDS))
        table = {(w["row"], w["column"]): w["tag"] for w in worlds}
        derived = Derived("parity", ("row", "column"), table)
        p = Policy(1, FIELDS + ("tag",), (Constraint(("identifier",), 2), Constraint(("parity",), 2)))
        g = make(self.path, worlds=worlds, derived=(derived,), p=p)
        # tag leaves two IDs but gives away the protected derived parity bit.
        self.assert_no_payload(g.release(TOKEN, "tag", ("tag",)), Status.BLOCK)
        self.assertEqual(g.release(TOKEN, "row", ("row",)).status, Status.ALLOW)
        g2 = make(self.path.with_name("id-only.db"), worlds=worlds, derived=(derived,),
                  p=Policy(1, FIELDS + ("tag",), (Constraint(("identifier",), 2),)))
        self.assertEqual(g2.release(TOKEN, "tag", ("tag",)).status, Status.ALLOW)

    def test_derived_mapping_total_and_no_input_expression(self):
        bad = Derived("parity", ("row", "column"), {("amber", "blue"): "x"})
        with self.assertRaises(ValueError):
            make(self.path, derived=(bad,))
        g = make(self.path)
        self.assert_no_payload(g.release(TOKEN, "expression", ("row == amber",)), Status.UNKNOWN)

    def test_unknown_and_block_no_mutation(self):
        g = make(self.path, p=policy(fields=("row", "column")))
        before = g._audit("reader")
        for fields in ((), "row", ["row", "row"], None, ["missing"], [None], [[]]):
            self.assert_no_payload(g.release(TOKEN, "id", fields), Status.UNKNOWN)
        self.assert_no_payload(g.release(TOKEN, "id", ("identifier",)), Status.BLOCK)
        self.assert_no_payload(g.release(TOKEN, "id", ("row", "column")), Status.BLOCK)
        self.assert_no_payload(g.release(TOKEN, "not valid id", ("row",)), Status.UNKNOWN)
        self.assertEqual(g._audit("reader"), before)

    def test_explicit_bootstrap_no_reset_on_restart(self):
        with self.assertRaises(sqlite3.Error):
            DurableGuard.open(self.path)
        self.assertFalse(self.path.exists())
        g = make(self.path)
        g.release(TOKEN, "r", ("row",))
        snap = g._audit("reader")
        with self.assertRaises(FileExistsError):
            make(self.path)
        self.assertEqual(DurableGuard.open(self.path)._audit("reader"), snap)
        # A worker on a missing file cannot create empty history implicitly.
        absent = DurableGuard(self.path.with_name("missing.db"))
        self.assert_no_payload(absent.release(TOKEN, "c", ("column",)), Status.UNKNOWN)
        self.assertFalse(absent.path.exists())

    def test_rollback_before_delivery_on_commit_failure(self):
        g = make(self.path)
        before = g._audit("reader")
        original = g._tx

        @contextmanager
        def fail_commit():
            with original() as c:
                yield c
                raise sqlite3.OperationalError("synthetic commit failure")

        with patch.object(g, "_tx", fail_commit):
            self.assert_no_payload(g.release(TOKEN, "r", ("row",)), Status.UNKNOWN)
        self.assertEqual(g._audit("reader"), before)
        self.assertEqual(g.release(TOKEN, "r", ("row",)).status, Status.ALLOW)

    def test_crash_after_reservation_before_delivery(self):
        g = make(self.path)
        ctx = mp.get_context("spawn")
        process = ctx.Process(target=_commit_then_exit, args=(self.path,))
        process.start()
        process.join(12)
        if process.is_alive():
            process.terminate(); process.join(); self.fail("worker timeout")
        self.assertEqual(process.exitcode, 0)
        self.assertEqual(g._audit("reader")["pending"], "crash")
        reopened = DurableGuard.open(self.path)
        self.assert_no_payload(reopened.release(OTHER, "c", ("column",)), Status.UNKNOWN)
        self.assertEqual(reopened.release(OTHER, "crash", ("row",)).status, Status.ALLOW)
        reopened._operator_delivery("reader", "crash", complete=True)
        self.assert_no_payload(reopened.release(TOKEN, "c", ("column",)), Status.BLOCK)

    def test_process_race_one_reservation_then_block(self):
        g = make(self.path)
        ctx = mp.get_context("spawn")
        gate, q = ctx.Event(), ctx.Queue()
        workers = [ctx.Process(target=_process_reserve, args=(self.path, t, key, key, gate, q))
                   for t, key in ((TOKEN, "row"), (OTHER, "column"))]
        for p in workers:
            p.start()
        gate.set()
        try:
            results = [q.get(timeout=12) for _ in workers]
            self.assertCountEqual([status for _, status, _ in results], ["ALLOW", "UNKNOWN"])
            winner = next(key for key, status, _ in results if status == "ALLOW")
            loser = "column" if winner == "row" else "row"
            self.assertEqual(g._audit("reader")["pending"], winner)
            g._operator_delivery("reader", winner, complete=True)
            self.assert_no_payload(g.release(TOKEN, loser, (loser,)), Status.BLOCK)
        finally:
            for p in workers:
                p.join(5)
                if p.is_alive():
                    p.terminate(); p.join()
            q.close(); q.join_thread()
        self.assertTrue(all(p.exitcode == 0 for p in workers))

    def test_prior_already_violates_policy_no_cosmetic_success(self):
        g = make(self.path, prior=(0,))
        self.assertFalse(g._audit("reader")["invariant_now"])
        self.assert_no_payload(g.release(TOKEN, "same", ("common",)), Status.BLOCK)

    def test_rare_outcome_blocks_all_possible_worlds(self):
        worlds = ({"tag": "rare", "id": "a"}, {"tag": "common", "id": "b"},
                  {"tag": "common", "id": "c"})
        for i in range(len(worlds)):
            g = make(self.path.with_name(f"rare-{i}.db"), i, worlds=worlds,
                     prior=tuple(range(len(worlds))),
                     p=Policy(1, ("tag",), (Constraint(("id",), 2),)))
            self.assert_no_payload(g.release(TOKEN, "r", ("tag",)), Status.BLOCK)

    def test_complete_payload_without_trusted_confirmation_stays_frozen(self):
        g = make(self.path)
        d = g.release(TOKEN, "r", ("row",))
        self.assertEqual(d.status, Status.ALLOW)
        # The audience may know the payload, but the operator cannot establish
        # that fact; the guard must not convert mere return into confirmation.
        self.assert_no_payload(g.release(TOKEN, "common", ("common",)), Status.UNKNOWN)
        g._operator_delivery("reader", "r", complete=True)
        self.assertEqual(g.release(TOKEN, "common", ("common",)).status, Status.ALLOW)

    def test_policy_update_race_linearizes_against_reservation(self):
        from concurrent.futures import ThreadPoolExecutor
        from threading import Barrier
        for i in range(8):
            g = make(self.path.with_name(f"policy-race-{i}.db"), p=policy(threshold=1))
            other = DurableGuard.open(g.path)
            b = Barrier(2)
            def reserve():
                b.wait(timeout=5)
                return other.release(TOKEN, "id", ("identifier",))
            def tighten():
                b.wait(timeout=5)
                g._operator_policy(policy(version=2, threshold=2))
            with ThreadPoolExecutor(max_workers=2) as pool:
                res = pool.submit(reserve)
                upd = pool.submit(tighten)
                decision = res.result(timeout=5)
                upd.result(timeout=5)
            snap = g._audit("reader")
            self.assertEqual(snap["current_version"], 2)
            if decision.status == Status.ALLOW:
                self.assertEqual(snap["reservations"], (("id", 1, "PENDING"),))
                self.assertFalse(snap["invariant_now"])
                self.assert_no_payload(g.release(TOKEN, "id", ("identifier",)), Status.UNKNOWN)
            else:
                self.assert_no_payload(decision, Status.BLOCK)
                self.assertEqual(snap["reservations"], ())
                self.assertTrue(snap["invariant_now"])

    def test_three_request_traces_and_observable_decisions(self):
        """Exhaustive CONTROLS over bounded worlds, three requests, delivery schedules.

        For each actual world and public history, status must match across worlds
        with identical prior visible history. In incomplete delivery, the
        observer gets only status and a prefix of whole field pairs (0 or 1).
        No trusted confirmation is made until the model receives ALL payload.
        """
        fields = (("row",), ("column",), ("identifier",), ("row", "common"), ("bad",))
        # 3 fixed delivery policies over all 5^3 traces × 4 worlds = 1500 traces.
        # Full, no delivery, first whole pair only (for two-field payloads).
        statuses = {}
        traces = transitions = comparisons = 0
        for delivery in ("full", "lost", "prefix"):
            for seq in itertools.product(fields, repeat=3):
                for i in ALL:
                    path = self.path.with_name(f"trace-{traces}.db")
                    g = make(path, i)
                    visible = ()
                    for k, f in enumerate(seq):
                        key = (seq, k, visible)
                        d = g.release(TOKEN, f"step-{k}", f)
                        if key in statuses:
                            self.assertEqual(d.status, statuses[key])
                            comparisons += 1
                        else:
                            statuses[key] = d.status
                        snap = g._audit("reader")
                        self.assertIn(i, snap["candidates"])
                        self.assertTrue(snap["invariant_now"])
                        if d.status == Status.ALLOW:
                            shown = d.payload if delivery == "full" else d.payload[:1] if delivery == "prefix" else ()
                            self.assertEqual(d.payload, tuple((field, WORLDS[i][field]) for field in f))
                            g._operator_delivery("reader", f"step-{k}", complete=(len(shown) == len(d.payload)))
                        else:
                            self.assertEqual(d.payload, ())
                            shown = ()
                        visible += ((d.status.value, shown),)
                        transitions += 1
                    traces += 1
                    path.unlink()
        self.assertEqual(traces, 1500)
        self.assertEqual(transitions, 4500)
        self.assertGreater(comparisons, 2000)
        print(f"\nA1 finite matrix: {traces} traces, {transitions} transitions, {comparisons} matched-view status comparisons")


if __name__ == "__main__":
    unittest.main()
