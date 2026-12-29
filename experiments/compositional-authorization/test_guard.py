"""Regression checks for the finite-world reference model (stdlib only)."""
import itertools
import unittest
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

from fixture import FIELDS, WORLDS, audit, make_guard
from guard import Constraint, Decision, FiniteGuard, Status


class GuardTests(unittest.TestCase):
    def test_matched_fixture(self):
        actual = audit()
        self.assertEqual(actual["worlds"], 4)
        self.assertTrue(all(v == 4 for k, v in actual.items() if k != "worlds"))

    def test_block_carries_no_values_and_does_not_change_state(self):
        g = make_guard(0)
        self.assertEqual(g.release("reader", ("row",)).status, Status.ALLOW)
        before = g._audit_candidates("reader")
        self.assertEqual(g.release("reader", ("column",)), Decision(Status.BLOCK))
        self.assertEqual(g._audit_candidates("reader"), before)

    def test_audience_not_channel_scope(self):
        g = make_guard(0, scopes=("group", "independent"))
        self.assertEqual(g.release("group", ("row",)).status, Status.ALLOW)
        self.assertEqual(g.release("group", ("column",)).status, Status.BLOCK)
        # Separate audience assumes no collusion; same shared scope needed
        # whenever recipients can pool their information.
        self.assertEqual(g.release("independent", ("column",)).status, Status.ALLOW)
        self.assertEqual(g.release("independent", ("row",)).status, Status.BLOCK)

    def test_unknown_scope_and_fields_fail_closed(self):
        g = make_guard(0)
        before = g._audit_candidates("reader")
        for scope, fields in [
            ("new", ("row",)), ("reader", ("unknown",)),
            ("reader", ()), ("reader", ("row", "row")),
            ("reader", "row"), ("reader", None), ("reader", ([],)),
        ]:
            with self.subTest(scope=scope, fields=fields):
                self.assertEqual(g.release(scope, fields), Decision(Status.UNKNOWN))
        self.assertEqual(g._audit_candidates("reader"), before)

    def test_explicit_allowlist_blocks_independently_of_inference(self):
        g = FiniteGuard(worlds=WORLDS, actual_index=0,
                        allowed_fields=("row", "column"), constraints=(),
                        scopes=("reader",))
        self.assertEqual(g.release("reader", ("identifier",)), Decision(Status.BLOCK))

    def test_conservative_outcome_independent_block(self):
        worlds = (
            {"tag": "rare", "secret": "a"},
            {"tag": "common", "secret": "b"},
            {"tag": "common", "secret": "c"},
        )
        for i in range(len(worlds)):
            g = FiniteGuard(worlds=worlds, actual_index=i, allowed_fields=("tag",),
                            constraints=(Constraint(("secret",), 2),), scopes=("reader",))
            # Even safe actual outcomes are blocked: the requested *shape*
            # would reveal a singleton under at least one possible outcome.
            self.assertEqual(g.release("reader", ("tag",)), Decision(Status.BLOCK))

    def test_all_required_constraints_apply(self):
        g = FiniteGuard(worlds=WORLDS, actual_index=0, allowed_fields=FIELDS,
                        constraints=(Constraint(("identifier",), 2),
                                     Constraint(("row",), 2)), scopes=("reader",))
        self.assertEqual(g.release("reader", ("row",)), Decision(Status.BLOCK))
        self.assertEqual(g.release("reader", ("column",)).status, Status.ALLOW)

    def test_duplicate_worlds_do_not_inflate_secret_diversity(self):
        worlds = ({"tag": "same", "secret": "a"}, {"tag": "same", "secret": "a"})
        with self.assertRaises(ValueError):
            FiniteGuard(worlds=worlds, actual_index=0, allowed_fields=("tag",),
                        constraints=(Constraint(("secret",), 2),), scopes=("reader",))

    def test_inconsistent_or_invalid_config_is_rejected(self):
        base = dict(worlds=WORLDS, actual_index=0, allowed_fields=FIELDS,
                    constraints=(Constraint(("identifier",), 2),), scopes=("reader",))
        for change in (
            {"actual_index": -1}, {"scopes": ("reader", "reader")},
            {"constraints": (Constraint(("identifier",), 5),)},
            {"constraints": (Constraint(("unknown",), 2),)},
            {"allowed_fields": ("unknown",)},
            {"worlds": ({"row": "amber"}, {"column": "blue"})},
        ):
            with self.subTest(change=change), self.assertRaises(ValueError):
                FiniteGuard(**(base | change))

    def test_atomic_shared_scope(self):
        # Concurrent individually allowable releases cannot both pass.
        for i in range(len(WORLDS)):
            g = make_guard(i)
            start = Barrier(2)
            def run(field):
                start.wait(timeout=5)
                return g.release("reader", (field,)).status
            with ThreadPoolExecutor(max_workers=2) as pool:
                a = pool.submit(run, "row")
                b = pool.submit(run, "column")
                self.assertCountEqual([a.result(timeout=5), b.result(timeout=5)],
                                      [Status.ALLOW, Status.BLOCK])

    def test_exhaustive_short_traces_preserve_declared_invariant(self):
        choices = (("row",), ("column",), ("identifier",), ("common",),
                   ("row", "column"), ("bad",))
        count = 0
        for i in range(len(WORLDS)):
            for trace in itertools.product(choices, repeat=3):
                g = make_guard(i)
                for request in trace:
                    before = g._audit_candidates("reader")
                    d = g.release("reader", request)
                    after = g._audit_candidates("reader")
                    self.assertIn(i, after)
                    self.assertGreaterEqual(len({WORLDS[j]["identifier"] for j in after}), 2)
                    if d.status == Status.ALLOW:
                        self.assertEqual(d.payload, tuple((f, WORLDS[i][f]) for f in request))
                        self.assertEqual(after, tuple(j for j in before
                            if all(WORLDS[j][f] == v for f, v in d.payload)))
                    else:
                        self.assertEqual(d.payload, ())
                        self.assertEqual(after, before)
                    count += 1
        self.assertEqual(count, 4 * (6 ** 3) * 3)


if __name__ == "__main__":
    unittest.main()
