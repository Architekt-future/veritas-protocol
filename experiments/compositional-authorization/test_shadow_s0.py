"""Supervisor and reporting controls; no production integrations."""
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import shadow_s0 as s

class ShadowTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.good = s.supervise("canary")
        if cls.good["status"] != "PASS": raise AssertionError(cls.good)

    def report(self, **kw):
        r = {k:self.good[k] for k in s.REPORT_KEYS}
        r.update(kw)
        return json.dumps(r).encode()

    def test_actual_canary(self):
        self.assertEqual(self.good["matches"],13)
        self.assertEqual(self.good["mismatches"],0)
        self.assertEqual(set(self.good),s.REPORT_KEYS|{"status"})

    def test_actual_faults(self):
        r=s.supervise("faults")
        self.assertEqual((r["status"],r["matches"],r["unknown"]),("PASS",14,4))

    def test_exact_counter_validation(self):
        self.assertEqual(s._validate("canary",self.report())[1],None)

    def test_divergence(self):
        self.assertEqual(s._validate("canary",self.report(matches=12,mismatches=1))[1],"DIVERGENCE")

    def test_wrong_distribution(self):
        self.assertEqual(s._validate("canary",self.report(allow=3,block=4))[1],"DIVERGENCE")

    def test_incomplete(self):
        self.assertEqual(s._validate("canary",self.report(checks=12))[1],"INCOMPLETE")

    def test_non_numeric(self):
        for v in (True,1.0,"52",-1,None):
            self.assertEqual(s._validate("canary",self.report(readcert=v))[1],"REPORT_SCHEMA")

    def test_invalid_report(self):
        for raw in (b'{',b'[]',b'null',b'\xff',b'['*1500+b']'*1500,self.report(scenario="faults"),
                    self.report(payload="synthetic-secret"),self.report()[:-1]+b',"checks":13}'):
            r,why=s._validate("canary",raw)
            self.assertIsNone(r);self.assertEqual(why,"REPORT_SCHEMA")

    def test_report_size(self):
        for raw in (b'',b'X'*(s.MAX_REPORT+1)):
            self.assertEqual(s._validate("canary",raw)[1],"REPORT_SIZE")

    def test_budget(self):
        for change in ({"readcert":257},{"state_bytes":200001},{"state_serializations":0}):
            self.assertEqual(s._validate("canary",self.report(**change))[1],"BUDGET")

    def test_actual_budget_hold(self):
        with patch.dict(s.LIMITS,{"canary":(13,1,200000)}):
            self.assertEqual(s.supervise("canary"),s._hold("canary","BUDGET"))

    def test_actual_divergence_hold(self):
        with patch.dict(s.EXPECTED,{"canary":(3,4,1,5)}):
            self.assertEqual(s.supervise("canary"),s._hold("canary","DIVERGENCE"))

    def test_actual_timeout(self):
        with patch.object(s,"TIMEOUT",0):
            self.assertEqual(s.supervise("canary"),s._hold("canary","TIMEOUT"))

    def test_unknown_scenario_not_echoed(self):
        self.assertEqual(s.supervise("payload-that-must-not-be-echoed"),s._hold("invalid","SCENARIO"))

    def test_no_retry_stop_batch(self):
        with patch.object(s,"supervise",side_effect=[self.good,s._hold("faults","DIVERGENCE")]) as run:
            r=s.batch(s.NAMES)
            self.assertEqual(r["status"],"HOLD")
            self.assertFalse(r["production_authority"])
            self.assertEqual(run.call_count,2)

    def test_worker_failure_not_echoed(self):
        with patch.object(s.subprocess,"Popen",side_effect=OSError("private-path")):
            self.assertEqual(s.supervise("canary"),s._hold("canary","SUPERVISOR_ERROR"))

    def test_temp_cleanup_and_environment_allowlist(self):
        # Actual subprocess: spy only on boundary parameters, no fake success.
        orig=s.subprocess.Popen
        seen=[]
        def start(*args,**kw):
            seen.append(kw.copy())
            return orig(*args,**kw)
        with patch.dict(os.environ,{"SYNTHETIC_PRODUCTION_TOKEN":"never-pass"}),patch.object(s.subprocess,"Popen",start):
            self.assertEqual(s.supervise("canary")["status"],"PASS")
        self.assertEqual(len(seen),1)
        self.assertEqual(set(seen[0]["env"]),{"PATH","LANG","HOME","TMPDIR"})
        self.assertTrue(seen[0]["close_fds"])
        self.assertTrue(seen[0]["start_new_session"])
        self.assertEqual(seen[0]["stdin"],s.subprocess.DEVNULL)
        self.assertFalse(Path(seen[0]["cwd"]).exists())

    def test_empty_batch_not_pass(self):
        self.assertEqual(s.batch(())["status"],"HOLD")

if __name__=="__main__":
    unittest.main()
