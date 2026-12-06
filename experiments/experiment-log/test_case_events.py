import json
import os
import unittest
from unittest.mock import patch

from case_events import CaseWriter, normalize


class TestCaseEvents(unittest.TestCase):
    def setUp(self):
        p = patch.dict(os.environ, GITHUB_REPOSITORY="Architekt-future/veritas-protocol", GITHUB_RUN_ID="42")
        p.start()
        self.addCleanup(p.stop)
        self.event = ("battery-smoke-t00", "synthetic-battery", "choice", "bank", "bank", "scored")

    def test_normalized_values_and_safe_sql(self):
        with patch("case_events.connection", return_value={}), patch(
            "case_events.psql", side_effect=["true", "INSERT 0 1", "INSERT 0 0"]
        ) as sql:
            writer = CaseWriter()
            writer.probe()
            self.assertTrue(writer.append(*self.event))
            self.assertFalse(writer.append(*self.event))
            invocation, env = sql.call_args.args
            self.assertNotIn("battery-smoke-t00", invocation)
            self.assertEqual(json.loads(env["EXPERIMENT_CASE_ROW"])["run_id"], 42)

    def test_reject_raw_text_and_inconsistent_status(self):
        for observed, status, reason in [
            ("some raw model text", "scored", None),
            ("bank", "invalid", "schema"),
            (None, "scored", None),
            (None, "request_failed", "unknown_failure"),
        ]:
            with self.subTest(observed=observed, status=status), self.assertRaises(ValueError):
                normalize(*self.event[:4], observed, status, reason)
        self.assertIn('"status":"invalid"', normalize(*self.event[:4], None, "invalid", "schema"))


if __name__ == "__main__":
    unittest.main()
