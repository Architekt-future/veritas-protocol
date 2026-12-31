"""Authored A3 local tests: real temp SQLite, no service/real data."""
from dataclasses import replace
from pathlib import Path
from unittest.mock import patch
from threading import Barrier, Thread
from contextlib import contextmanager
import json, shutil, sqlite3, subprocess, sys, tempfile, unittest

from fixture import WORLDS,FIELDS
from guard import Constraint,Status
from guard_a1 import Policy
from guard_a2 import Receipt,wire
from guard_a3 import Witness,Replica,Worker

T1="synthetic-channel-one-0001"
T2="synthetic-channel-two-0002"
T3="synthetic-channel-other-003"


def setup(path,actual=0,worlds=WORLDS,prior="all",two=True,minimum=2):
    if prior=="all": prior=tuple(range(len(worlds)))
    scopes={"reader":prior}
    credentials={T1:"reader",T2:"reader"}
    if two:
        scopes["other"]=tuple(range(len(worlds)));credentials[T3]="other"
    return Witness.create(path,worlds=worlds,actual_index=actual,audiences=scopes,
                          credentials=credentials,policy=Policy(1,FIELDS,(Constraint(("identifier",),minimum),)))


class A3Tests(unittest.TestCase):
    def setUp(self):
        d=tempfile.TemporaryDirectory();self.addCleanup(d.cleanup);self.p=Path(d.name)
        self.w,self.b=setup(self.p/"root.db")
        self.primary=self.p/"primary.db";Replica.provision(self.primary,self.w,self.b,1)
        self.g=Worker.attach(self.w,self.b,1,self.primary,self.p/"a.db")
        self.idle=Worker.attach(self.w,self.b,1,self.primary,self.p/"b.db")

    def get(self,name,fields,worker=None,token=T1,gen=1):
        worker=worker or self.g
        return worker.prepare(token,f"g{gen}:{name}",fields)

    def fresh(self,gen):
        pr=self.p/f"primary-{gen}.db";Replica.provision(pr,self.w,self.b,gen)
        return Worker.attach(self.w,self.b,gen,pr,self.p/f"cache-{gen}.db")

    def test_primary_rollback_only_active_idle_caches_untouched(self):
        before=self.p/"old-primary.db";shutil.copyfile(self.primary,before)
        self.assertEqual(self.get("row",("row",)).decision.status,Status.ALLOW)
        active_bytes=self.g.cache.path.read_bytes();idle_bytes=self.idle.cache.path.read_bytes()
        shutil.copyfile(before,self.primary)
        self.assertEqual(self.g.cache.path.read_bytes(),active_bytes)
        self.assertEqual(self.idle.cache.path.read_bytes(),idle_bytes)
        self.assertEqual(self.get("column",("column",), self.idle,T2).decision.status,Status.BLOCK)
        self.assertEqual(self.get("column",("column",)).decision.status,Status.BLOCK)
        self.assertEqual(self.get("common",("common",),self.idle).decision.status,Status.ALLOW)

    def test_primary_loss_keep_and_fence(self):
        old=self.get("row",("row",)).envelope
        self.primary.unlink()
        self.assertEqual(self.get("common",("common",)).decision.status,Status.UNKNOWN)
        pos=self.w.recover(self.b,"recover",1,"KEEP");self.assertEqual(pos["generation"],2)
        new=self.fresh(2)
        self.assertEqual(self.get("row",("row",)).decision.status,Status.UNKNOWN)
        self.assertEqual(self.get("column",("column",),self.idle).decision.status,Status.UNKNOWN)
        self.assertEqual(self.get("column",("column",),new,T2,2).decision.status,Status.BLOCK)
        self.assertEqual(self.get("common",("common",),new,T2,2).decision.status,Status.ALLOW)
        self.assertEqual(new.release(T1,"g1:row",("row",)).status,Status.UNKNOWN)
        receipt=self.w.receiver(self.b,"reader").observe(old,wire(old.payload))
        self.assertEqual(new.accept(receipt),"UNKNOWN")
        self.assertEqual(self.w.receipt_status(self.b,1,"reader","g1:row"),"UNKNOWN")
        self.assertEqual(self.w.audit(self.b,"reader")["family"],[["common","row"]])

    def test_prefix_recovery_widens_no_narrow(self):
        self.get("row",("row",));self.get("common",("common",))
        self.w.recover(self.b,"recover",1,"PREFIX",{"reader":["row"]})
        self.assertEqual(self.w.audit(self.b,"reader")["family"],[["row"],["common","row"]])
        new=self.fresh(2)
        self.assertEqual(self.get("common",("common",),new,T1,2).decision.status,Status.ALLOW)
        self.assertEqual(self.get("column",("column",),new,T1,2).decision.status,Status.BLOCK)
        self.assertEqual(self.get("row",("row",),new,T1,2).decision.status,Status.ALLOW)

    def test_envelope_partial_progress_and_no_fresh_guess(self):
        self.get("row",("row",))
        self.w.recover(self.b,"recover",1,"ENVELOPE")
        before=self.w.audit(self.b,"reader")["family"]
        self.assertEqual(len(before),6)
        self.assertIn(["row"],before)
        new=self.fresh(2)
        self.assertEqual(self.get("common",("common",),new,T1,2).decision.status,Status.ALLOW)
        self.assertEqual(self.get("column",("column",),new,T1,2).decision.status,Status.UNKNOWN)
        self.assertEqual(self.get("row",("row",),new,T1,2).decision.status,Status.UNKNOWN)
        self.assertEqual(self.get("id",("identifier",),new,T1,2).decision.status,Status.BLOCK)
        self.assertTrue(all("common" in f for f in self.w.audit(self.b,"reader")["family"]))

    def test_false_prefix_refused_and_keep_never_restores_precision(self):
        self.get("row",("row",))
        with self.assertRaises(ValueError): self.w.recover(self.b,"fake",1,"PREFIX",{"reader":["column"]})
        self.assertEqual(self.w.position(self.b)["generation"],1)
        self.w.recover(self.b,"wide",1,"ENVELOPE")
        before=self.w.audit(self.b,"reader")["family"]
        with self.assertRaises(ValueError): self.w.recover(self.b,"narrow",2,"PREFIX",{"reader":["row"]})
        self.w.recover(self.b,"keep",2,"KEEP")
        self.assertEqual(self.w.audit(self.b,"reader")["family"],before)

    def test_policy_history_change_invalidates_fixed_envelope(self):
        self.get("row",("row",))
        self.w.policy(self.b,"relax",1,Policy(2,FIELDS,(Constraint(("identifier",),1),)))
        self.get("id",("identifier",))
        self.w.policy(self.b,"tighten",1,Policy(3,FIELDS,(Constraint(("identifier",),2),)))
        self.w.recover(self.b,"recover",1,"ENVELOPE")
        self.assertFalse(self.w.audit(self.b,"reader")["fixed_history"])
        self.assertEqual(len(self.w.audit(self.b,"reader")["family"]),16)
        new=self.fresh(2)
        self.assertEqual(self.get("common",("common",),new,T1,2).decision.status,Status.UNKNOWN)
        self.assertEqual(self.get("id",("identifier",),new,T1,2).decision.status,Status.BLOCK)

    def test_noop_bump_preserves_fixed_historical_envelope(self):
        self.get("row",("row",))
        self.w.policy(self.b,"noop",1,Policy(2,FIELDS,(Constraint(("identifier",),2),)))
        self.assertEqual(self.get("row",("row",)).decision.status,Status.UNKNOWN)
        self.w.recover(self.b,"recover",1,"ENVELOPE")
        self.assertTrue(self.w.audit(self.b,"reader")["fixed_history"])
        self.assertEqual(len(self.w.audit(self.b,"reader")["family"]),6)

    def test_missing_witness_no_writer_no_rebootstrap(self):
        self.get("row",("row",))
        backup=self.p/"saved-root.db";self.w.path.rename(backup)
        for f in ("row","common","column"):
            self.assertEqual(self.get("fresh-"+f,(f,)).decision.status,Status.UNKNOWN)
        with self.assertRaises(sqlite3.Error): self.w.recover(self.b,"recover",1,"KEEP")
        replacement,new_binding=setup(self.w.path)
        self.assertNotEqual(new_binding,self.b)
        self.assertEqual(self.get("column",("column",)).decision.status,Status.UNKNOWN)
        with self.assertRaises(ValueError): Replica.provision(self.p/"wrong.db", replacement,self.b,1)
        self.w.path.unlink();backup.rename(self.w.path)
        self.assertEqual(self.get("column",("column",)).decision.status,Status.BLOCK)

    def test_process_restart_same_witness(self):
        self.get("row",("row",))
        cmd="""import sys
from guard_a2 import Binding
from guard_a3 import Witness,Worker
p,e,g,primary,cache,t=sys.argv[1:]
w=Worker(Witness(p),Binding(e,g),1,primary,cache)
print(w.release(t,'g1:column',('column',)).status.value)
print(w.release(t,'g1:common',('common',)).status.value)
"""
        r=subprocess.run([sys.executable,"-c",cmd,str(self.w.path),self.b.epoch,self.b.genesis,
                          str(self.primary),str(self.idle.cache.path),T2],capture_output=True,text=True,check=True)
        self.assertEqual(r.stdout.splitlines(),["BLOCK","ALLOW"])

    def test_cross_process_sqlite_contention(self):
        cmd="""import sys
from guard_a2 import Binding
from guard_a3 import Witness,Worker
p,e,g,primary,cache,t,f=sys.argv[1:]
w=Worker(Witness(p),Binding(e,g),1,primary,cache)
print(w.release(t,'g1:'+f,(f,)).status.value)
"""
        base=[sys.executable,"-c",cmd,str(self.w.path),self.b.epoch,self.b.genesis,str(self.primary)]
        a=subprocess.Popen(base+[str(self.g.cache.path),T1,"row"],stdout=subprocess.PIPE,text=True)
        b=subprocess.Popen(base+[str(self.idle.cache.path),T2,"column"],stdout=subprocess.PIPE,text=True)
        out=[a.communicate(timeout=10)[0].strip(),b.communicate(timeout=10)[0].strip()]
        self.assertEqual(a.returncode,0);self.assertEqual(b.returncode,0)
        self.assertCountEqual(out,["ALLOW","BLOCK"])

    def test_postcommit_failure_exact_retry_and_pending_charge(self):
        real=self.g._sync;calls=0
        def fail(s):
            nonlocal calls
            calls+=1
            if calls==2: raise sqlite3.OperationalError("lost checkpoint ACK")
            return real(s)
        with patch.object(self.g,"_sync",side_effect=fail):
            r=self.get("row",("row",))
        self.assertEqual(r.decision.status,Status.UNKNOWN);self.assertIsNone(r.envelope)
        self.assertEqual(self.w.receipt_status(self.b,1,"reader","g1:row"),"RESERVED")
        self.assertEqual(self.get("column",("column",),self.idle).decision.status,Status.BLOCK)
        self.assertEqual(self.get("row",("row",),self.idle).decision.status,Status.ALLOW)
        self.assertEqual(self.get("row",("column",),self.idle).decision.status,Status.UNKNOWN)

    def test_fence_between_commit_and_response(self):
        real=self.w._transaction;calls=0
        @contextmanager
        def rotate_on_second(*args,**kwargs):
            nonlocal calls
            calls+=1
            if calls==2: Witness(self.w.path).recover(self.b,"fence",1,"KEEP")
            with real(*args,**kwargs) as s: yield s
        with patch.object(self.w,"_transaction",side_effect=rotate_on_second):
            r=self.get("row",("row",))
        self.assertEqual(r.decision.status,Status.UNKNOWN);self.assertIsNone(r.envelope)
        self.assertTrue(self.primary.exists())
        self.assertEqual(self.get("fresh-old-generation",("common",),self.idle).decision.status,Status.UNKNOWN)
        new=self.fresh(2)
        self.assertEqual(self.get("column",("column",),new,T1,2).decision.status,Status.BLOCK)
        self.assertEqual(self.get("common",("common",),new,T1,2).decision.status,Status.ALLOW)

    def test_receipt_hmac_scope_exact_ack_loss_and_audit_only(self):
        r=self.get("row",("row",)).envelope
        rec=self.w.receiver(self.b,"reader")
        self.assertIsNone(rec.observe(r,wire(r.payload)[:-1]))
        self.assertIsNone(self.w.receiver(self.b,"other").observe(r,wire(r.payload)))
        self.assertEqual(self.g.accept(True),"REJECTED")
        good=rec.observe(r,wire(r.payload))
        self.assertEqual(self.g.accept(replace(good,signature="0"*64)),"REJECTED")
        body=json.loads(good.body);body["generation"]=2
        self.assertEqual(self.g.accept(Receipt(json.dumps(body),good.signature)),"UNKNOWN")
        real=self.g._sync;calls=0
        def fail(s):
            nonlocal calls
            calls+=1
            if calls==2: raise sqlite3.OperationalError("lost receipt ACK")
            return real(s)
        with patch.object(self.g,"_sync",side_effect=fail):
            self.assertEqual(self.g.accept(good),"UNKNOWN")
        self.assertEqual(self.w.receipt_status(self.b,1,"reader","g1:row"),"CONFIRMED")
        before=self.w.position(self.b)
        self.assertEqual(self.idle.accept(good),"CONFIRMED")
        self.assertEqual(self.w.position(self.b),before)
        self.assertEqual(self.get("column",("column",)).decision.status,Status.BLOCK)

    def test_delayed_receipt_after_policy_bump_audit_only(self):
        r=self.get("row",("row",)).envelope
        receipt=self.w.receiver(self.b,"reader").observe(r,wire(r.payload))
        self.w.policy(self.b,"bump",1,Policy(2,FIELDS,(Constraint(("identifier",),2),)))
        self.assertEqual(self.get("row",("row",)).decision.status,Status.UNKNOWN)
        self.assertEqual(self.g.accept(receipt),"CONFIRMED")
        self.assertEqual(self.w.receipt_status(self.b,1,"reader","g1:row"),"CONFIRMED")
        self.assertEqual(self.get("common",("common",)).decision.status,Status.ALLOW)
        self.assertEqual(self.get("column",("column",)).decision.status,Status.BLOCK)

    def test_admin_idempotent_after_lost_policy_and_recovery_result(self):
        p=Policy(2,FIELDS,(Constraint(("identifier",),2),))
        # Deliberately discard return (simulated reply loss after durable commit).
        self.w.policy(self.b,"p",1,p)
        verified=self.w.admin_readback(self.b,"p")
        self.assertEqual(verified["version"],2)
        self.assertEqual(self.w.policy(self.b,"p",1,p),verified)
        with self.assertRaises(ValueError): self.w.policy(self.b,"p",1,Policy(3,FIELDS,(Constraint(("identifier",),1),)))
        self.w.recover(self.b,"f",1,"KEEP")
        first=self.w.admin_readback(self.b,"f")
        self.assertEqual(self.w.recover(self.b,"f",1,"KEEP"),first)
        self.w.recover(self.b,"next",2,"KEEP")
        self.assertEqual(self.w.recover(self.b,"f",1,"KEEP"),first)
        self.assertEqual(self.w.position(self.b)["generation"],3)
        with self.assertRaises(ValueError): Replica.provision(self.p/"stale.db",self.w,self.b,2)

    def test_dishonest_valid_receipt_no_authorization_leverage(self):
        from guard_a2 import mac
        r=self.get("row",("row",)).envelope
        rec=self.w.receiver(self.b,"reader")
        lie=Receipt(r.body,mac(rec._receipt_key,"complete-v1",r.body))
        self.assertEqual(self.g.accept(lie),"CONFIRMED")
        self.assertEqual(self.get("column",("column",)).decision.status,Status.BLOCK)
        self.assertEqual(self.get("common",("common",)).decision.status,Status.ALLOW)

    def test_unknown_prior_scope_auth_and_derived(self):
        from guard_a1 import Derived
        d=Derived("group",("row",),{(r,):r for r in ("amber","green")})
        w,b=Witness.create(self.p/"derived.db",worlds=WORLDS,actual_index=0,derived=(d,),
                         audiences={"known":(0,1),"unknown":None},credentials={T1:"known",T2:"unknown"},
                         policy=Policy(1,FIELDS+("group",),(Constraint(("identifier",),2),)))
        pr=self.p/"derived-primary.db";Replica.provision(pr,w,b,1)
        g=Worker.attach(w,b,1,pr,self.p/"derived-cache.db")
        self.assertEqual(g.release(T2,"g1:x",("common",)).status,Status.UNKNOWN)
        self.assertEqual(g.release(T1,"g1:x",("group",)).status,Status.ALLOW)
        self.assertEqual(g.release(T1,"g1:y",("column",)).status,Status.BLOCK)
        self.assertEqual(g.release("bad","g1:x",("common",)).status,Status.UNKNOWN)
        self.assertEqual(g.release(T1,"g1:x",("missing",)).status,Status.UNKNOWN)

    def test_own_witness_rollback_negative_outside_contract(self):
        # Independent idle primary/cache untouched. Roll back the *witness*
        # itself: no remaining monotone anchor, so this is deliberately unsafe.
        idle_primary=self.p/"idle-primary.db";Replica.provision(idle_primary,self.w,self.b,1)
        stale=Worker.attach(self.w,self.b,1,idle_primary,self.p/"idle-extra.db")
        old=self.p/"root-backup.db";shutil.copyfile(self.w.path,old)
        self.assertEqual(self.get("row",("row",)).decision.status,Status.ALLOW)
        fresh_bytes=stale.cache.path.read_bytes()
        shutil.copyfile(old,self.w.path)
        self.assertEqual(stale.cache.path.read_bytes(),fresh_bytes)
        self.assertEqual(self.get("column",("column",)).decision.status,Status.UNKNOWN)
        self.assertEqual(self.get("column",("column",),stale).decision.status,Status.ALLOW)

    def test_witness_accidental_body_corruption_refused(self):
        self.get("row",("row",))
        with sqlite3.connect(self.w.path) as c:
            c.execute("UPDATE state SET body=body||' '")
        self.assertEqual(self.get("column",("column",)).decision.status,Status.UNKNOWN)
        self.assertEqual(self.get("common",("common",)).decision.status,Status.UNKNOWN)

    def test_malformed_cache_and_disjoint_scope_positive(self):
        with sqlite3.connect(self.idle.cache.path) as c:
            c.execute("UPDATE checkpoint SET seq=999999")
        self.assertEqual(self.get("row",("row",),self.idle).decision.status,Status.UNKNOWN)
        self.assertEqual(self.get("row",("row",)).decision.status,Status.ALLOW)
        self.assertEqual(self.get("column",("column",),self.g,T3).decision.status,Status.ALLOW)

if __name__=="__main__":
    unittest.main()
