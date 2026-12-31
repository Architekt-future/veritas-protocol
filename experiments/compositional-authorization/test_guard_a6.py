"""A6 actual SQLite tests; private volatile cache under A5 contract."""
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Barrier,Thread
from unittest.mock import patch
import json
import shutil
import unittest

from fixture import FIELDS,WORLDS
from test_guard_a5 import setup as setup_a5,policy,T1,T2,T3,T4
from guard import Status
from guard_a1 import _json
from guard_a2 import wire
from guard_a4 import LostReply,Node,Config
from guard_a5 import Lineage,open_epoch,provision_epoch
from guard_a6 import VerifiedLineage,open_cached,provision_cached


def setup(p,cap=16,actual=0,worlds=WORLDS,minimum=2):
    l,_=setup_a5(p,cap,actual,worlds,minimum)
    v=VerifiedLineage(l)
    return v,open_cached(p,v)

def rotate(p,g,members=None):
    cert=g.rotate(members)
    assert cert is not None
    n=g.continuation(cert)
    provision_cached(p,n)
    return n,open_cached(p,n),cert

class A6Tests(unittest.TestCase):
    def setUp(self):
        d=TemporaryDirectory();self.addCleanup(d.cleanup);self.p=Path(d.name)
        self.v,self.g=setup(self.p)
    def r(self,f,rid="r",token=T1,g=None,gen=1):
        return (g or self.g).release(token,f"g{gen}:{rid}",(f,))

    def test_warm_skips_certified_prefix_but_fresh_slots_chosen(self):
        calls=[];orig=Node.readcert
        def count(n,slot):
            calls.append(slot);return orig(n,slot)
        with patch.object(Node,"readcert",count):
            for _ in range(10): self.assertIsNotNone(self.g.audit("reader"))
        self.assertEqual(calls,[s for s in range(1,11) for _ in range(4)])
        self.assertEqual(self.g._prefix.slot,10)
        self.assertTrue(all(n.readcert(10) is not None for n in self.g.nodes))

    def test_stale_warm_cache_catches_up_to_other_writer(self):
        self.g.audit("reader")
        other=open_epoch(self.p,self.v.lineage)
        self.assertIs(self.r("row",g=other).status,Status.ALLOW)
        self.assertIs(self.r("column","col",g=self.g).status,Status.BLOCK)
        self.assertEqual(self.g.audit("reader")["family"],[["row"]])

    def test_no_quorum_replay_read_receipt_admin_never_cache_hit(self):
        x=self.g.prepare(T1,"g1:row",("row",))
        receipt=self.v.receiver("reader").observe(x.envelope,wire(x.envelope.payload))
        self.assertEqual(self.g.accept(receipt),"CONFIRMED")
        self.assertIsNotNone(self.g.recover("op",{"other":1},{"other":"KEEP"}))
        self.g.nodes[2].online=self.g.nodes[3].online=False
        self.assertIs(self.g.prepare(T1,"g1:row",("row",)).decision.status,Status.UNKNOWN)
        self.assertIsNone(self.g.audit("reader"))
        self.assertEqual(self.g.accept(receipt),"UNKNOWN")
        self.assertEqual(self.g.receipt_status(1,"reader","g1:row"),"UNKNOWN")
        self.assertIsNone(self.g.admin_readback("op"))
        self.assertIsNone(self.g.rotate())
        self.g.nodes[2].online=True
        self.assertIs(self.r("column","col").status,Status.BLOCK)

    def test_changed_quorum_repeated_fixed_rollback_and_warm_frontier(self):
        a,b,c,d=self.g.nodes;old=a.path.read_bytes();d.online=False
        self.assertIs(self.r("row").status,Status.ALLOW)
        for i in range(2):
            a.path.write_bytes(old);d.online=True;c.online=False
            self.assertIs(self.r("column",f"col{i}").status,Status.BLOCK)
            self.assertIs(self.r("common",f"const{i}").status,Status.ALLOW)
        cold=open_cached(self.p,self.v);cold.nodes[2].online=False
        self.assertIs(self.r("column","cold",g=cold).status,Status.BLOCK)

    def test_lost_chosen_reply_does_not_skip_unapplied_slot(self):
        self.g.audit("reader");self.g.nodes[3].online=False
        old=self.g.nodes[0].path.read_bytes()
        def fail(_):raise LostReply("durable but unpublished")
        self.g.after_votes=fail
        self.assertIs(self.r("row").status,Status.UNKNOWN)
        self.assertEqual(self.g._prefix.slot,1)
        self.g.nodes[0].path.write_bytes(old)
        self.g.nodes[3].online=True;self.g.nodes[2].online=False
        self.g.after_votes=None
        self.assertIs(self.r("column","col").status,Status.BLOCK)
        self.assertEqual(self.g.audit("reader")["family"],[["row"]])

    def test_all_ordered_warm_quorum_pairs_and_rollback_identities(self):
        for off_before in range(4):
            for off_after in range(4):
                for rolled in range(4):
                    with self.subTest(before=off_before,after=off_after,rolled=rolled),TemporaryDirectory() as dp:
                        v,g=setup(dp);p=g.nodes[rolled].path;old=p.read_bytes()
                        self.assertIsNotNone(g.audit("reader"))
                        def fail(_):raise LostReply("chosen but not learned")
                        other=open_cached(dp,v,after_votes=fail)
                        other.nodes[off_before].online=False
                        self.assertIs(other.release(T1,"g1:row",("row",)).status,Status.UNKNOWN)
                        p.write_bytes(old)
                        g.nodes[off_after].online=False
                        self.assertIs(g.release(T2,"g1:col",("column",)).status,Status.BLOCK)
                        self.assertEqual(g.audit("reader")["family"],[["row"]])

    def test_discard_reconstructs_not_reset(self):
        self.assertIs(self.r("row").status,Status.ALLOW)
        self.g.discard()
        self.assertEqual(self.g._prefix.slot,0)
        self.assertIs(self.r("column","col").status,Status.BLOCK)
        self.assertIs(self.r("row","r").status,Status.ALLOW)

    def test_returned_private_objects_do_not_mutate_cache(self):
        self.r("row")
        old=self.g.audit("reader");old["family"].clear();old["reservations"].clear()
        outcome=self.g.recover("fence",{"other":1},{"other":"KEEP"})
        outcome["generations"]["reader"]=99
        self.assertEqual(self.g.audit("reader")["family"],[["row"]])
        self.assertEqual(self.g.audit("reader")["generation"],1)
        self.assertIs(self.r("column","col").status,Status.BLOCK)

    def test_warm_scope_fence_and_policy_from_other_coordinator(self):
        self.r("row")
        other=open_cached(self.p,self.v)
        self.assertIsNotNone(other.policy("p2",1,policy(2)))
        self.assertIsNotNone(other.recover("fence",{"reader":1},{"reader":"KEEP"}))
        self.assertIs(self.r("row").status,Status.UNKNOWN)
        self.assertIs(self.r("column","col",gen=2).status,Status.BLOCK)
        self.assertIs(self.r("row","other",T3).status,Status.ALLOW)

    def test_seal_elsewhere_fences_warm_cache(self):
        self.r("row"); other=open_epoch(self.p,self.v.lineage)
        cert=other.rotate();self.assertIsNotNone(cert)
        n=self.v.advance(cert);provision_cached(self.p,n);fresh=open_cached(self.p,n)
        self.assertIs(self.r("column","new",g=fresh).status,Status.BLOCK)
        self.assertIs(self.r("row","old").status,Status.UNKNOWN)
        self.assertIsNone(self.g.audit("reader"))
        proof=self.g.rotate();self.assertEqual(proof["value"],cert["value"])
        proof["value"]="garbage"
        self.assertEqual(self.g.rotate()["value"],cert["value"])

    def test_cap_and_ack_lost_terminal_reconciled(self):
        with TemporaryDirectory() as dp:
            v,g=setup(dp,cap=2);g.release(T1,"g1:row",("row",));g.audit("reader")
            old=g.nodes[0].path.read_bytes();g.nodes[3].online=False
            def fail(_):raise LostReply("unpublished seal")
            g.after_votes=fail
            self.assertIsNone(g.rotate(("X","B0","C0","D0")))
            g.nodes[0].path.write_bytes(old);g.nodes[3].online=True;g.nodes[2].online=False
            g.after_votes=None
            n,h,c=rotate(dp,g,("Y","B0","C0","D0"))
            self.assertEqual(c["slot"],3)
            self.assertEqual(json.loads(n.current().initial)["_a5_epoch"]["members"][0],"X")
            self.assertIs(h.release(T2,"g1:col",("column",)).status,Status.BLOCK)

    def test_receipt_identity_recovered_from_cached_lineage(self):
        x=self.g.prepare(T1,"g1:row",("row",))
        r=self.v.receiver("reader").observe(x.envelope,wire(x.envelope.payload))
        n,h,c=rotate(self.p,self.g)
        self.assertEqual(h.prepare(T2,"g1:row",("row",)),x)
        self.assertEqual(h.accept(r),"CONFIRMED")
        self.assertEqual(h.receipt_status(1,"reader","g1:row"),"CONFIRMED")
        self.assertIs(self.r("column","col",g=h).status,Status.BLOCK)
        h.discard();self.assertEqual(h.receipt_status(1,"reader","g1:row"),"CONFIRMED")

    def test_verified_lineage_cold_and_incremental_counts(self):
        n,h,c=rotate(self.p,self.g)
        n2,h2,c2=rotate(self.p,h)
        checks=[];orig=Config.valid
        def valid(cfg,cert,slot):
            checks.append(slot);return orig(cfg,cert,slot)
        with patch.object(Config,"valid",valid):
            q=VerifiedLineage(n2.lineage);self.assertEqual(len(checks),2)
            open_cached(self.p,q);self.assertEqual(len(checks),2)
            open_cached(self.p,n2.lineage);self.assertEqual(len(checks),4)
            self.assertEqual(n.advance(c2).current(),n2.current())
            self.assertEqual(len(checks),5)

    def test_validated_lineage_copies_mutable_proof_container(self):
        n,h,c=rotate(self.p,self.g)
        arr=list(n.lineage.proofs);untrusted=Lineage(n.lineage.root,arr)
        q=VerifiedLineage(untrusted);arr.clear()
        self.assertEqual(q.current(),n.current());self.assertEqual(len(q.lineage.proofs),1)

    def test_invalid_lineage_not_cached_as_valid(self):
        n,h,c=rotate(self.p,self.g)
        bad=json.loads(_json(c));bad["votes"].clear()
        with self.assertRaises(ValueError): self.v.advance(bad)
        with self.assertRaises(ValueError): VerifiedLineage(Lineage(self.v.lineage.root,(_json(bad),)))
        with self.assertRaises(ValueError): n.advance(c)

    def test_archive_removed_cold_and_warm_chain_equivalent(self):
        self.r("row");n,h,c=rotate(self.p,self.g)
        shutil.rmtree(self.p/self.v.current().binding.epoch)
        cold=open_cached(self.p,n.lineage)
        self.assertIs(self.r("column","col",g=cold).status,Status.BLOCK)
        self.assertIs(self.r("common","const",g=h).status,Status.ALLOW)
        self.assertIs(self.r("column","col2",g=h).status,Status.BLOCK)

    def test_same_instance_reentrant_callback_fail_closed(self):
        seen=[]
        def callback(_):
            seen.append(self.g.audit("reader"))
            seen.append(self.g.rotate())
        self.g.after_votes=callback
        self.assertIs(self.r("row").status,Status.ALLOW)
        self.assertEqual(seen,[None,None]);self.g.after_votes=None
        self.assertIs(self.r("column","col").status,Status.BLOCK)

    def test_callback_mutated_cert_not_applied_to_cache(self):
        def callback(cert): cert["value"]='{"kind":"audit","scope":"reader"}'
        self.g.after_votes=callback
        self.assertIs(self.r("row").status,Status.UNKNOWN)
        self.assertEqual(self.g._prefix.slot,0)
        self.g.after_votes=None
        self.assertIs(self.r("column","col").status,Status.BLOCK)

    def test_concurrent_warm_coordinators_conflicting_views(self):
        self.g.audit("reader");g2=open_cached(self.p,self.v);g2.audit("reader")
        gate=Barrier(2);out=[]
        def run(g,f):
            gate.wait();out.append(self.r(f,f,g=g).status)
        a=Thread(target=run,args=(self.g,"row"));b=Thread(target=run,args=(g2,"column"))
        a.start();b.start();a.join();b.join()
        self.assertEqual(len(out),2);self.assertLessEqual(out.count(Status.ALLOW),1)
        self.assertTrue(all(not {"row","column"}<=set(f) for f in self.g.audit("reader")["family"]))

    def test_partial_three_voters_works_but_no_spare(self):
        self.r("row");c=self.g.rotate();n=self.v.advance(c)
        cfg=n.current();p=self.p/cfg.binding.epoch;p.mkdir()
        for a in ("A","B","C"):Node.create(p/(a+".db"),a,cfg)
        h=open_cached(self.p,n)
        self.assertIs(self.r("column","col",g=h).status,Status.BLOCK)
        self.assertIs(self.r("common","common",g=h).status,Status.ALLOW)
        h.nodes[0].online=False
        self.assertIs(self.r("common","again",g=h).status,Status.UNKNOWN)
        self.assertIsNone(h.audit("reader"))
        with self.assertRaises(FileExistsError):provision_cached(self.p,n)
        self.assertFalse((p/"D.db").exists())

    def test_two_rollback_fork_warm_cache_does_not_rescan_old_conflict(self):
        # Outside fixed-one contract: warm cache no longer observes old fork
        # on each request. Preserve this negative control, not a safety claim.
        a,b,c,d=self.g.nodes;old_a,old_b=a.path.read_bytes(),b.path.read_bytes()
        d.online=False;first=self.r("row")
        a.path.write_bytes(old_a);b.path.write_bytes(old_b)
        fork=open_cached(self.p,self.v);fork.nodes[2].online=False
        second=self.r("column","col",g=fork)
        self.assertIs(first.status,Status.ALLOW);self.assertIs(second.status,Status.ALLOW)
        observed=dict(first.payload+second.payload)
        self.assertEqual(len({w["identifier"] for w in WORLDS if all(w[f]==v for f,v in observed.items())}),1)
        d.online=True
        self.assertIs(self.r("common","warm").status,Status.ALLOW)
        cold=open_cached(self.p,self.v)
        self.assertIsNone(cold.audit("reader"))
        self.g.discard();self.assertIsNone(self.g.audit("reader"))

    def test_private_ram_mutation_negative_control(self):
        # Arbitrary trusted process memory replacement is outside A4/A5/A6.
        first=self.r("row")
        s=json.loads(self.g._prefix.state);s["family"]["reader"]=[[]]
        self.g._prefix=replace(self.g._prefix,state=_json(s))
        second=self.r("column","col")
        self.assertIs(first.status,Status.ALLOW);self.assertIs(second.status,Status.ALLOW)
        observed=dict(first.payload+second.payload)
        self.assertEqual(len({w["identifier"] for w in WORLDS if all(w[f]==v for f,v in observed.items())}),1)

    def test_inflight_old_payload_after_successor_operations_remains_charged(self):
        control=[]
        def nested(_):
            other=open_cached(self.p,self.v)
            n,h,c=rotate(self.p,other)
            control.append(self.r("column","col",g=h).status)
            control.append(self.r("common","other",T3,g=h).status)
        self.g.after_votes=nested
        x=self.g.prepare(T1,"g1:late",("row",))
        self.assertIs(x.decision.status,Status.ALLOW)
        self.assertEqual(control,[Status.BLOCK,Status.ALLOW])
        self.assertIs(self.r("row","late").status,Status.UNKNOWN)

if __name__=="__main__":unittest.main()
