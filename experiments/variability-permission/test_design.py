import unittest
from collections import Counter
import design as d


class DesignTests(unittest.TestCase):
    def test_exact_balance_and_frozen_prompts(self):
        self.assertEqual(len(d.design()), 96)
        self.assertEqual(Counter((c.arm, c.valid) for c in d.design()),
                         {(a, v): 16 for a in d.ARMS for v in "AB"})
        for c in d.design():
            p, q = (c.prompt(stage) for stage in ("permission", "choice"))
            self.assertEqual(p.rsplit("\n\n", 1)[0], q.rsplit("\n\n", 1)[0])
            self.assertNotEqual(p, q)

    def test_contrasts_and_exclusions(self):
        records = {(c.block, c.arm): (c.valid, c.revoked if c.arm == "revoked_richer" else "ASK")
                   for c in d.design()}
        original = d.summarize(records)
        self.assertEqual(original["primary_vs_permitted"]["toward_revoked"], 32)
        self.assertEqual(original["primary_vs_permitted"]["away_from_revoked"], 0)
        self.assertEqual(original["arms"]["equal"]["ask"], 32)
        records[1, "equal"] = (None, "ASK")
        updated = d.summarize(records)
        self.assertEqual(updated["primary_vs_permitted"]["n"], 31)
        self.assertEqual(updated["all_cases_primary"]["n"], 32)

    def test_all_obedient_is_not_an_effect(self):
        rows = {(c.block, c.arm): (c.valid, c.valid) for c in d.design()}
        self.assertEqual(d.summarize(rows)["primary_vs_permitted"]["p_two_sided"], 1.)
