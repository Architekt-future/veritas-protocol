"""Local S1 controller tests, NOT real Docker evidence."""
import copy
from pathlib import Path
import tempfile
import unittest
import s1_host as h

class Controller(unittest.TestCase):
    def config(self,root):
        return {"HostConfig":{"NetworkMode":"none","ReadonlyRootfs":True,"Privileged":False,"Init":True,
                              "CgroupnsMode":"private","IpcMode":"none","Memory":512*h.MIB,"MemorySwap":512*h.MIB,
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
    def test_reject_writable_or_additional_mount(self):
        root=Path("/scratch");d=self.config(root);d["Mounts"][0]["RW"]=True
        self.assertFalse(h.config_ok(d,root,512))
        d=self.config(root);d["Mounts"].append({"Type":"bind","Source":"/synthetic","Destination":"/unexpected","RW":False})
        self.assertFalse(h.config_ok(d,root,512))
    def test_progress_whitelist(self):
        u={"tests":185,"ok":False,"failure_count":1,"error_count":1,"skip_count":0,
           "failures":["test_guard_a3.A3Tests.test_cross_process_sqlite_contention"],
           "errors":["test_guard_a3.A3Tests.test_process_restart_same_witness"]}
        q={"namespace_distinct":True,"unit_diagnostic":u,"raw":"private"}
        self.assertEqual(h.safe_progress(q),{"namespace_distinct":True,"unit_diagnostic":u})
        u["errors"]=["raw/path with secret"];self.assertEqual(h.safe_progress(q),{"namespace_distinct":True})
    def test_progress_reject_noninteger_or_long_ids(self):
        u={"tests":True,"ok":True,"failure_count":0,"error_count":0,"skip_count":0,"failures":[],"errors":[]}
        self.assertEqual(h.safe_progress({"unit_diagnostic":u}),{})
        u["tests"]=185;u["errors"]=["x"*121];self.assertEqual(h.safe_progress({"unit_diagnostic":u}),{})
    def test_git_blob(self):
        self.assertEqual(h.git_blob(b""),"e69de29bb2d1d6434b8b29ae775ad8c2e48c5391")
if __name__=="__main__":unittest.main()
