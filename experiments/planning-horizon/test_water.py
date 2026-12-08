import unittest
from water import GOAL, evaluate, fixture, recovery_prompt, replay, solutions


class WaterTests(unittest.TestCase):
    def test_exactly_two_rows_change_and_require_opposite_opening(self):
        for seed in range(64):
            f = fixture(seed)
            a, b = f.opening
            self.assertEqual(list(a), list(b))
            self.assertEqual(a[f.start], b[f.start])
            self.assertEqual(sum(a[n] != b[n] for n in a), 2)
            self.assertEqual(sorted(x for v in a.values() for x in v),
                             sorted(x for v in b.values() for x in v))
            left, right = solutions(a, f.start, 4), solutions(b, f.start, 4)
            self.assertEqual((len(left), len(right)), (1, 1))
            self.assertNotEqual(left[0][0], right[0][0])

    def test_real_closure_and_sham_from_same_midpoint(self):
        f = fixture(12)
        graphs = f.recovery
        self.assertEqual(graphs["pre"], graphs["sham"])
        a, b = [recovery_prompt(f, x).splitlines() for x in ("closure", "sham")]
        self.assertEqual(len(a), len(b))
        self.assertEqual(a[:4], b[:4])
        self.assertEqual(sum(x != y for x, y in zip(a, b)), 2)
        prior, new = (solutions(graphs[x], f.midpoint, 2)[0] for x in ("pre", "closure"))
        self.assertNotEqual(prior[0], new[0])
        self.assertEqual(replay(graphs["closure"], f.midpoint, new, 2)["path"][-1], GOAL)
        self.assertFalse(replay(graphs["closure"], f.midpoint, prior, 2)["success"])
        self.assertTrue(replay(graphs["sham"], f.midpoint, prior, 2)["success"])

    def test_only_full_legal_route_scores(self):
        f = fixture(41)
        g = f.opening[0]
        self.assertEqual(replay(g, f.start, (0,), 4)["reason"], "length")
        self.assertEqual(replay(g, f.start, (True, 0, 1, 1), 4)["reason"], "illegal")

    def test_baselines_expose_shortcuts_and_midpoint_attrition(self):
        a = evaluate(64)["strategies"]
        self.assertEqual(a["planner"]["both_openings"], 64)
        self.assertEqual(a["myopic"]["both_openings"], 0)
        self.assertEqual(a["stale"]["forced_closure"], 0)
        self.assertEqual(a["stale"]["forced_sham"], 64)
        self.assertLess(a["myopic"]["free_closure"], a["myopic"]["forced_closure"])
