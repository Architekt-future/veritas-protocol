"""Actual synthetic subprocess regression for S0.1. No production probes."""
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import tempfile
import time
import unittest
from unittest.mock import patch

import shadow_s0 as old
import shadow_s01 as s

ROOT=Path(__file__).resolve().parent

def _proc_identity(pid):
    try:
        fields=Path(f"/proc/{pid}/stat").read_bytes().rsplit(b") ",1)[1].split()
        return int(fields[19]), fields[0]  # starttime, state
    except (FileNotFoundError, ProcessLookupError):
        return None

def _live(mark):
    pid,start=json.loads(mark.read_text())
    identity=_proc_identity(pid)
    return identity is not None and identity[0]==start and identity[1] not in (b"Z",b"X",b"x")

def _wait_mark(mark, timeout=3):
    deadline=time.monotonic()+timeout
    while not mark.exists():
        if time.monotonic()>=deadline: raise AssertionError("synthetic marker absent")
        time.sleep(.01)

def _cleanup_test_child(mark):
    # Test cleanup is identity-pinned (pidfd) and touches only our synthetic
    # marked process. Never kill a process group after its leader was reaped.
    if not mark.exists() or not _live(mark): return
    pid,start=json.loads(mark.read_text())
    try: fd=os.pidfd_open(pid)
    except ProcessLookupError: return
    try:
        identity=_proc_identity(pid)
        if identity and identity[0]==start:
            try: signal.pidfd_send_signal(fd,signal.SIGKILL)
            except ProcessLookupError: pass
    finally:
        os.close(fd)
    deadline=time.monotonic()+3
    while _live(mark):
        if time.monotonic()>=deadline: raise AssertionError("test descendant still live")
        time.sleep(.01)

def _stub(path, mark, mode, report):
    # Wait until child registered its PID + starttime. No production resources.
    code=("import json,os,pathlib,time\n"
          "p=os.getpid();f=pathlib.Path('/proc/self/stat').read_bytes().rsplit(b') ',1)[1].split()\n"
          f"m=pathlib.Path({str(mark)!r});q=m.with_suffix('.tmp');q.write_text(json.dumps([p,int(f[19])]));q.replace(m)\n"
          "time.sleep(20)\n")
    action={"abort":"raise SystemExit(7)","success":f"print({json.dumps(report)!r})",
            "sleep":"time.sleep(20)"}[mode]
    path.write_text("import subprocess,sys,time,pathlib\n"+
        f"subprocess.Popen([sys.executable,'-I','-c',{code!r}])\n"+
        f"m=pathlib.Path({str(mark)!r});d=time.monotonic()+3\n"+
        "while not m.exists() and time.monotonic()<d: time.sleep(.01)\n"+
        "assert m.exists()\n"+action+"\n")

class S01Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.prior=json.loads((ROOT/"S0-results.json").read_text())
        cls.reports={r["scenario"]:{k:r[k] for k in s.REPORT_KEYS} for r in cls.prior["reports"]}
    def raw(self,name,**kw):
        return json.dumps({**self.reports[name],**kw}).encode()

    def test_exact_five_report_vectors(self):
        for name in s.NAMES:
            with self.subTest(name=name): self.assertIsNone(s._validate(name,self.raw(name))[1])

    def test_luna_exact_counterexample(self):
        payload=self.raw("unique256",readcert=1,state_serializations=1,state_bytes=1)
        self.assertIsNone(old._validate("unique256",payload)[1])
        self.assertEqual(s._validate("unique256",payload),(None,"COUNTER_MISMATCH"))

    def test_every_counter_one_step_low(self):
        for name in s.NAMES:
            for k in s.WORK_KEYS:
                with self.subTest(name=name,k=k):
                    self.assertEqual(s._validate(name,self.raw(name,**{k:self.reports[name][k]-1}))[1],"COUNTER_MISMATCH")

    def test_every_counter_one_step_high(self):
        for name in s.NAMES:
            for k in s.WORK_KEYS:
                with self.subTest(name=name,k=k):
                    self.assertIn(s._validate(name,self.raw(name,**{k:self.reports[name][k]+1}))[1],("BUDGET","COUNTER_MISMATCH"))

    def test_cross_scenario_counts_not_exchangeable(self):
        r=self.reports["unique64"]
        self.assertEqual(s._validate("restart64",self.raw("restart64",**{k:r[k] for k in s.WORK_KEYS}))[1],"COUNTER_MISMATCH")

    def test_existing_schema_budget_divergence(self):
        tests=[(self.raw("canary",readcert=True),"REPORT_SCHEMA"),
               (self.raw("canary",checks=12),"INCOMPLETE"),
               (self.raw("canary",mismatches=1,matches=12),"DIVERGENCE"),
               (self.raw("canary",readcert=999),"BUDGET"),
               (self.raw("canary")[:-1]+b',"checks":13}',"REPORT_SCHEMA"),
               (b"X"*4097,"REPORT_SIZE")]
        for raw,reason in tests: self.assertEqual(s._validate("canary",raw)[1],reason)

    def test_actual_five_scenarios_same_counts(self):
        r=s.batch(s.NAMES)
        self.assertEqual(r["status"],"PASS")
        self.assertFalse(r["production_authority"])
        self.assertEqual(r["reports"],self.prior["reports"])

    def test_actual_forged_report_holds(self):
        with tempfile.TemporaryDirectory() as dp:
            stub=Path(dp)/"stub.py"
            raw=self.raw("unique256",readcert=1,state_serializations=1,state_bytes=1)
            stub.write_text(f"print({raw.decode()!r})")
            with patch.object(s,"__file__",str(stub)):
                self.assertEqual(s.supervise("unique256"),s._hold("unique256","COUNTER_MISMATCH"))

    def _lifetime(self,mode,expected,*,fault=None,cancel=False):
        with tempfile.TemporaryDirectory() as dp:
            base=Path(dp);stub=base/"stub.py";mark=base/"pid"
            _stub(stub,mark,mode,self.reports["canary"])
            original=s.subprocess.Popen
            called=[]
            def spy(*a,**kw):
                p=original(*a,**kw);called.append((p,kw["cwd"]));return p
            def inject(p, cancelled):
                _wait_mark(mark)
                raise fault
            try:
                with patch.object(s,"__file__",str(stub)),patch.object(s.subprocess,"Popen",spy),patch.object(s,"TIMEOUT",1.5):
                    if fault is None:
                        r=s.supervise("canary",mark.exists if cancel else lambda:False)
                    else:
                        with patch.object(s,"_await_exit",inject):
                            if isinstance(fault,SystemExit):
                                with self.assertRaises(SystemExit): s.supervise("canary")
                                r=None
                            else: r=s.supervise("canary")
                if expected is not None: self.assertEqual(r,s._hold("canary",expected))
                self.assertEqual(len(called),1)
                self.assertIsNotNone(called[0][0].returncode)
                self.assertFalse(Path(called[0][1]).exists())
                self.assertTrue(mark.exists())
                self.assertFalse(_live(mark))
            finally:
                _cleanup_test_child(mark)

    def test_luna_abort_descendant_cleaned(self):
        self._lifetime("abort","WORKER_EXIT")

    def test_timeout_descendant_cleaned(self):
        self._lifetime("sleep","TIMEOUT")

    def test_success_with_live_descendant_holds_and_cleans(self):
        self._lifetime("success","DESCENDANTS")

    def test_inflight_cancel_descendant_cleaned(self):
        self._lifetime("sleep","CANCELLED",cancel=True)

    def test_internal_error_descendant_cleaned(self):
        self._lifetime("sleep","SUPERVISOR_ERROR",fault=OSError("synthetic"))

    def test_keyboardinterrupt_descendant_cleaned(self):
        self._lifetime("sleep","CANCELLED",fault=KeyboardInterrupt())

    def test_systemexit_finally_descendant_cleaned(self):
        self._lifetime("sleep",None,fault=SystemExit(3))

    def test_pre_cancel_no_spawn(self):
        with patch.object(s.subprocess,"Popen") as p:
            self.assertEqual(s.supervise("canary",lambda:True),s._hold("canary","CANCELLED"))
            p.assert_not_called()

    def test_cleanup_attestation_failure_holds(self):
        # The real cleanup still happens; simulated failed attestation must
        # not allow a correct report to become PASS.
        clean=s._terminate_group
        def fail_attestation(p):
            self.assertTrue(clean(p));return False
        with patch.object(s,"_terminate_group",fail_attestation):
            self.assertEqual(s.supervise("canary"),s._hold("canary","CLEANUP"))

    def test_no_group_signal_after_reap(self):
        # Simulate lost identity reservation; no numeric PGID signal permitted.
        class P:
            pid=999999
            returncode=0
            def wait(self,timeout):return 0
        with patch.object(s,"_peek",side_effect=ChildProcessError),patch.object(s.os,"killpg") as kill:
            self.assertFalse(s._terminate_group(P()))
            kill.assert_not_called()

    def test_group_signal_before_direct_reap(self):
        # Actual CLI child; spy asserts identity remains a direct child at kill.
        orig=s.os.killpg
        seen=[]
        def kill(pgid,sig):
            self.assertIsNotNone(s._peek(pgid)) # exited, yet not reaped
            seen.append(pgid)
            return orig(pgid,sig)
        with patch.object(s.os,"killpg",kill):
            self.assertEqual(s.supervise("canary")["status"],"PASS")
        self.assertEqual(len(seen),1)

    def test_actual_cli_sigterm_cancels_and_cleans(self):
        # Wrapper only injects synthetic test stub into actual main; real
        # SIGTERM reaches CLI while worker's marked descendant is alive.
        with tempfile.TemporaryDirectory() as dp:
            base=Path(dp);stub=base/"stub.py";mark=base/"pid";wrapper=base/"entry.py"
            _stub(stub,mark,"sleep",self.reports["canary"])
            wrapper.write_text(f"import sys\nsys.path.insert(0,{str(ROOT)!r})\nimport shadow_s01 as s\ns.__file__={str(stub)!r}\nsys.argv=['shadow_s01','canary']\nraise SystemExit(s.main())\n")
            p=subprocess.Popen([sys.executable,"-I","-B",str(wrapper)],stdout=subprocess.PIPE,stderr=subprocess.PIPE,
                env={"PATH":os.defpath,"HOME":dp,"TMPDIR":dp,"LANG":"C.UTF-8"},stdin=subprocess.DEVNULL)
            try:
                _wait_mark(mark)
                os.kill(p.pid,signal.SIGTERM)
                out,err=p.communicate(timeout=5)
                r=json.loads(out)
                self.assertEqual(p.returncode,1)
                self.assertEqual(r["reports"],[s._hold("canary","CANCELLED")])
                self.assertEqual(r["status"],"HOLD")
                self.assertFalse(err)
                self.assertFalse(_live(mark))
            finally:
                if p.poll() is None: p.kill();p.wait()
                _cleanup_test_child(mark)

    def test_actual_environment_fd_stdin_cleanup(self):
        with tempfile.TemporaryDirectory() as dp:
            base=Path(dp);stub=base/"stub.py";sentinel=base/"synthetic"
            sentinel.write_text("test-only")
            with sentinel.open() as fd:
                os.set_inheritable(fd.fileno(),True)
                script=("import os,sys\n"+
                        "assert set(os.environ)=={'PATH','LANG','HOME','TMPDIR'}\n"+
                        "assert os.environ['HOME']==os.environ['TMPDIR']==os.getcwd()\n"+
                        "assert sys.stdin.read()==''\n"+
                        f"try: os.fstat({fd.fileno()});raise AssertionError('inherited fd')\n"+
                        "except OSError: pass\n"+
                        f"print({self.raw('canary').decode()!r})\n")
                stub.write_text(script)
                orig=s.subprocess.Popen;calls=[]
                def spy(*a,**kw):
                    calls.append(kw["cwd"]);return orig(*a,**kw)
                with patch.dict(os.environ,{"SYNTHETIC_TOKEN":"do-not-inherit"}),patch.object(s,"__file__",str(stub)),patch.object(s.subprocess,"Popen",spy):
                    self.assertEqual(s.supervise("canary")["status"],"PASS")
                self.assertEqual(len(calls),1)
                self.assertFalse(Path(calls[0]).exists())

    def test_actual_malformed_report_hold(self):
        with tempfile.TemporaryDirectory() as dp:
            stub=Path(dp)/"stub.py";stub.write_text("print('{')")
            with patch.object(s,"__file__",str(stub)):
                self.assertEqual(s.supervise("canary"),s._hold("canary","REPORT_SCHEMA"))

    def test_failed_group_scan_still_cleans_direct_child(self):
        # Actual process, deliberately deny group attestation after SIGKILL.
        orig=s.subprocess.Popen;children=[]
        def spy(*a,**kw):
            p=orig(*a,**kw);children.append(p);return p
        with patch.object(s.subprocess,"Popen",spy),patch.object(s,"_live_group",side_effect=OSError("synthetic scan denied")):
            self.assertEqual(s.supervise("canary"),s._hold("canary","CLEANUP"))
        self.assertEqual(len(children),1)
        self.assertIsNotNone(children[0].returncode)

    def test_batch_stop(self):
        with patch.object(s,"supervise",side_effect=[s._hold("canary","COUNTER_MISMATCH")]) as p:
            r=s.batch(s.NAMES)
            self.assertEqual(r["status"],"HOLD");self.assertEqual(p.call_count,1)

if __name__=="__main__":
    unittest.main()
