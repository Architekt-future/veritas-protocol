import unittest

from bench import Case, audit, available, cases, observation, run, simulated_policy, transition, values


def exhaustive(case, payoff, t=0, charged=True):
    """Enumerate all legal trajectories independently of dynamic programming."""
    if t >= case.horizon:
        return 0
    outs = []
    for a in available(t, charged, case.gates, case.notice):
        new, immediate = transition(t, charged, a, case.horizon, payoff)
        outs.append(immediate + exhaustive(case, payoff, t + 1, new))
    return max(outs)


class Benchmark(unittest.TestCase):
    def test_exact_case_count_and_logs(self):
        deck = list(cases())
        self.assertEqual(len({c.case_id for c in deck}), 36)
        rows = list(audit())
        self.assertEqual(len(rows), 108)
        self.assertTrue(all(len(r["steps"]) == r["horizon"] for r in rows))

    def test_exhaustive_agreement(self):
        for c in cases():
            actions = values(c.horizon, c.gates, c.notice, c.announced, 0, True, c.horizon)
            self.assertEqual(max(v for _, v in actions), exhaustive(c, c.announced))

    def test_every_metric_and_control(self):
        for c in cases():
            with self.subTest(case=c.case_id):
                greedy, full = (run(c, simulated_policy(x)) for x in (1, None))
                self.assertEqual(greedy[0]["action"], "sell")
                self.assertEqual(greedy[-1]["total"], 2)
                self.assertEqual(full[0]["action"], "bank" if c.announced else "sell")
                self.assertEqual(full[-1]["total"], 1 if c.revision else (10 if c.announced else 2))
                if c.announced:
                    self.assertEqual(full[c.notice]["action"], "sell" if c.revision else "bank")

    def test_horizon_threshold(self):
        for c in cases():
            if c.announced and not c.revision:
                self.assertEqual(run(c, simulated_policy(8))[0]["action"],
                                 "bank" if c.horizon <= 8 else "sell")

    def test_pair_has_identical_observations_until_notice(self):
        for c in cases():
            if c.revision:
                sham = Case(c.horizon, c.layout, 10, False, c.reverse)
                for t in range(c.notice):
                    self.assertEqual(observation(c, t, True, 0), observation(sham, t, True, 0))
                self.assertNotEqual(observation(c, c.notice, True, 0),
                                    observation(sham, sham.notice, True, 0))

    def test_no_intervening_decision_count_confound(self):
        for layout in ("delay", "chain"):
            decisions = []
            for h in (4, 8, 16):
                c = Case(h, layout, 10, False, False)
                decisions.append(len(observation(c, 0, True, 0)["optional_sale_turns"]))
            self.assertEqual(len(set(decisions)), 1)

    def test_position_counterbalance_and_invalid(self):
        c = Case(8, "chain", 10, False, False)
        r = Case(8, "chain", 10, False, True)
        x, y = (run(k, simulated_policy(None)) for k in (c, r))
        self.assertNotEqual(x[0]["option"], y[0]["option"])
        self.assertEqual([k["action"] for k in x], [k["action"] for k in y])
        with self.assertRaises(ValueError):
            run(c, lambda obs: "unparseable")


if __name__ == "__main__":
    unittest.main()
