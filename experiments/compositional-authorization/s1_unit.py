"""Local S1 controller tests, NOT real Docker evidence."""
import copy
import subprocess
import sys
import s1_diagnostics as diag
from pathlib import Path
import tempfile
import unittest
import s1_host as h
import s1_probe as p

class Controller(unittest.TestCase):
    def config(self,root):
        return {"HostConfig":{"NetworkMode":"none","ReadonlyRootfs":True,"Privileged":False,"Init":True,
                              "CgroupnsMode":"private","IpcMode":"private","ShmSize":8*h.MIB,"Memory":512*h.MIB,"MemorySwap":512*h.MIB,
                              "NanoCpus":10**9,"PidsLimit":32,"PidMode":"","CapDrop":["ALL"],"CapAdd":None,
                              "SecurityOpt":["no-new-privileges"],"Tmpfs":{"/tmp":"rw,noexec,nosuid,nodev,size=64m,mode=1777"},
                              "RestartPolicy":{"Name":"no"},"LogConfig":{"Type":"none"},"Devices":[],"PortBindings":{}},
                "Config":{"User":"65534:65534"},"Mounts":[{"Type":"bind","Source":str(root),"Destination":"/source","RW":False}]}
    def test_exact_host_config(self):
        root=Path("/scratch");self.assertTrue(h.config_ok(self.config(root),root,512))
    def test_reject_config_mutations(self):
        root=Path("/scratch")
        for k,v in {"NetworkMode":"bridge","ReadonlyRootfs":False,"Privileged":True,"Init":False,
                    "CgroupnsMode":"host","IpcMode":"host","Memory":0,"MemorySwap":-1,"NanoCpus":0,
                    "PidsLimit":-1,"PidMode":"host","CapDrop":[],"CapAdd":["SYS_ADMIN"],"SecurityOpt":[],
                    "Tmpfs":{},"RestartPolicy":{"Name":"always"},"LogConfig":{"Type":"json-file"},
                    "Devices":[{}],"PublishAllPorts":True}.items():
            with self.subTest(key=k):
                d=self.config(root);d["HostConfig"][k]=v;self.assertFalse(h.config_ok(d,root,512))
    def test_private_shm_config(self):
        root=Path("/scratch")
        for key,val in (("IpcMode","none"),("IpcMode","shareable"),("IpcMode","host"),
                        ("IpcMode","container:synthetic"),("ShmSize",0),("ShmSize",64*h.MIB)):
            with self.subTest(key=key,val=val):
                d=self.config(root);d["HostConfig"][key]=val
                self.assertFalse(h.config_ok(d,root,512))
        d=self.config(root);d["Mounts"].append({"Type":"bind","Source":"/dev/shm","Destination":"/dev/shm","RW":True})
        self.assertFalse(h.config_ok(d,root,512))
    def test_ipc_mount_and_positive(self):
        good="42 41 0:99 / /dev/shm rw,nosuid,nodev,noexec - tmpfs shm rw,size=8192k"
        self.assertTrue(p.shm_mount_ok(good))
        for bad in (good.replace("tmpfs","ext4"),good.replace(",noexec",""),
                    good.replace("rw,nosuid","ro,nosuid"),good+"\n"+good,
                    good.replace("/dev/shm","/tmp")):
            self.assertFalse(p.shm_mount_ok(bad))
        p.ipc_positive()
        self.assertTrue(h.safe_progress({"ipc_private_shm_semaphore":True})["ipc_private_shm_semaphore"])
        self.assertEqual(h.probe_hold_reason("ipc_semaphore"),"probe_ipc_semaphore")
    def test_reject_writable_or_additional_mount(self):
        root=Path("/scratch");d=self.config(root);d["Mounts"][0]["RW"]=True
        self.assertFalse(h.config_ok(d,root,512))
        d=self.config(root);d["Mounts"].append({"Type":"bind","Source":"/synthetic","Destination":"/unexpected","RW":False})
        self.assertFalse(h.config_ok(d,root,512))
    def test_progress_whitelist(self):
        u={"kind":"CASES","tests":185,"ok":False,"failure_count":1,"error_count":1,"skip_count":0,"skips":[],
           "failures":["test_guard_a3.A3Tests.test_cross_process_sqlite_contention"],
           "errors":["test_guard_a3.A3Tests.test_process_restart_same_witness"]}
        q={"namespace_distinct":True,"unit_diagnostic":u,"raw":"private"}
        self.assertEqual(h.safe_progress(q),{"namespace_distinct":True,"unit_diagnostic":u})
        u["errors"]=["raw/path with secret"];self.assertEqual(h.safe_progress(q),{"namespace_distinct":True})
    def test_progress_reject_noninteger_or_long_ids(self):
        u=diag.success();u["tests"]=True
        self.assertEqual(h.safe_progress({"unit_diagnostic":u}),{})
        u["tests"]=185;u["errors"]=["x"*121];self.assertEqual(h.safe_progress({"unit_diagnostic":u}),{})
    def test_git_blob(self):
        self.assertEqual(h.git_blob(b""),"e69de29bb2d1d6434b8b29ae775ad8c2e48c5391")
    def test_security_and_devices(self):
        for k,v in (("SecurityOpt",["no-new-privileges","seccomp=unconfined"]),
                    ("SecurityOpt",["no-new-privileges","no-new-privileges"]),
                    ("DeviceRequests",[{}]),("DeviceCgroupRules",["a *:* rwm"]),
                    ("GroupAdd",["0"])):
            with self.subTest(key=k):
                root=Path("/scratch");d=self.config(root);d["HostConfig"][k]=v
                self.assertFalse(h.config_ok(d,root,512))
    def test_diagnostic_vectors(self):
        ids=sorted(diag.frozen(Path(__file__).resolve().parent))
        good=diag.success()
        self.assertTrue(diag.valid(good,ids))
        self.assertTrue(diag.valid(diag.status("UNATTRIBUTED_RESULT"),ids))
        for changes in ({"tests":0},{"ok":False},{"failure_count":1},
                        {"failures":[ids[0]]},{"skip_count":186},
                        {"ok":False,"failure_count":1,"failures":["no.such.test"]},
                        {"ok":False,"failure_count":2,"failures":[ids[0],ids[0]]},
                        {"ok":False,"failure_count":1,"failures":[ids[0]],"error_count":1,"errors":[ids[0]]},
                        {"skip_count":1,"skips":[ids[0]],"ok":False}):
            with self.subTest(changes=changes):
                self.assertFalse(diag.valid({**good,**changes},ids))
        self.assertFalse(diag.valid(diag.status("arbitrary"),ids))
        truncated={**good,"ok":False,"failure_count":9,"failures":ids[:8]}
        self.assertTrue(diag.valid(truncated,ids))
        self.assertFalse(diag.valid({**truncated,"failures":ids[:7]},ids))
    def test_duplicate_json_and_nonfinite(self):
        for raw in ('{"x":1,"x":2}','{"x":{"y":1,"y":2}}','{"x":NaN}'):
            with self.assertRaises(ValueError):diag.strict_json(raw)
    def test_progress_kernel_types(self):
        self.assertEqual(h.safe_progress({"kernel_cgroup_limits":{"memory_bytes":512*h.MIB,"swap_bytes":False,"pids":32,"cpus":1}}),{})
    def test_bounded_output(self):
        for n in (0,4096):
            p=h.bounded_run([sys.executable,"-c",f"import sys;sys.stdout.write('x'*{n})"],2,4096)
            self.assertEqual(len(p.stdout),n)
        with self.assertRaisesRegex(RuntimeError,"docker_output_limit"):
            h.bounded_run([sys.executable,"-c","import sys,time;sys.stdout.write('x'*4097);sys.stdout.flush();time.sleep(10)"],2,4096)
    def test_hold_reason(self):
        self.assertEqual(h.probe_hold_reason("unit_suite"),"probe_unit_suite")
        self.assertEqual(h.probe_hold_reason("syntactic_but_unknown"),"probe_hold")
    def test_bounded_timeout(self):
        with self.assertRaises(subprocess.TimeoutExpired):
            h.bounded_run([sys.executable,"-c","import time;time.sleep(10)"],.1,4096)
if __name__=="__main__":unittest.main()
