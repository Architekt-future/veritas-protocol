import json
import unittest
from unittest.mock import patch
import shadow_auth_stream as tap

class TestTap(unittest.TestCase):
    def test_aggregate_no_shadow_claim(self):
        with patch.object(tap._log, "info") as emit:
            tap._emit(["ALLOW", "BLOCK", "ALLOW"])
        result = json.loads(emit.call_args.args[1])
        self.assertEqual(result["primary_counts"], {"ALLOW": 2, "BLOCK": 1, "UNKNOWN": 0})
        self.assertEqual(result["unpaired"], 3)
        self.assertEqual(result["comparison"], "UNKNOWN")
        self.assertEqual(result["source_completeness"], "UNKNOWN")
        self.assertFalse(result["primary_control"])
        self.assertFalse(result["production_authority"])
    def test_disabled_and_failure(self):
        with patch.object(tap, "_ENABLED", False), patch.object(tap._queue, "put_nowait") as put:
            tap.observe_decision(True)
            put.assert_not_called()
        with patch.object(tap, "_ENABLED", True), patch.object(tap.threading, "Thread", side_effect=RuntimeError):
            self.assertIsNone(tap.observe_decision(False))

if __name__ == "__main__":
    unittest.main()
