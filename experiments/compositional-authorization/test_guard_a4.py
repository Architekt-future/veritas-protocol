"""Authored A4 controls; actual temp SQLite files, fixed synthetic membership."""
from dataclasses import replace
from pathlib import Path
from threading import Barrier,Thread
from tempfile import TemporaryDirectory
import json
import hashlib
import shutil
import unittest

from fixture import FIELDS,WORLDS
from guard import Constraint,Status
from guard_a1 import Policy
from guard_a2 import wire,Receipt
from guard_a4 import provision,Coordinator,Node,LostReply,Q

T1="synthetic-channel-one-0001"
T2="synthetic-channel-two-0002"
T3="synthetic-channel-other-003"
T4="synthetic-channel-unknown-04"

def policy(v=1,minimum=2):
    return Policy(v,FIELDS,(Constraint(("identifier",),minimum),))

def setup(path,actual=0,worlds=WORLDS,minimum=2):
    prior=tuple(range(len(worlds)))
    return provision(path,worlds=worlds,actual_index=actual,
                     audiences={"reader":prior,"other":prior,"unknown":None},
                     credentials={T1:"reader",T2:"reader",T3:"other",T4:"unknown"},
                     policy=policy(minimum=minimum))

class A4Tests(unittest.TestCase):
    def setUp(self):
        d=TemporaryDirectory();self.addCleanup(d.cleanup);self.p=Path(d.name)
        self.cfg,self.nodes=setup(self.p)
        self.a,self.b,self.c,self.d=self.nodes
        self.g=Coordinator(self.cfg,self.nodes)

    def fresh(self,hook=None): return Coordinator(self.cfg,self.nodes,hook)
    def status(self,field,rid,token=T1,g=None,gen=1):
        return (g or self.g).release(token,f"g{gen}:{rid}",(field,)).status
    def snap(self,n): return n.path.read_bytes()
    def restore(self,n,b): n.path.write_bytes(b)

    def test_one_outage(self):
        self.d.online=False
        self.assertIs(self.status("row","row"),Status.ALLOW)
        self.assertIs(self.status("column","col",T2),Status.BLOCK)
        self.assertIs(self.status("common","common"),Status.ALLOW)

    def test_one_rollback_stale_worker_cross_generation(self):
        old=self.snap(self.a)
        idle=self.fresh()
        self.assertIs(self.status("row","row"),Status.ALLOW)
        self.assertEqual(self.g.recover("fence",{"reader":1},{"reader":"KEEP"})["generations"]["reader"],2)
        self.restore(self.a,old)
        self.assertIs(self.status("column","old",T2,idle),Status.UNKNOWN)
        self.assertIs(self.status("column","new",T2,idle,2),Status.BLOCK)
        self.assertIs(self.status("row","other",T3,idle),Status.ALLOW)

    def test_one_rollback_and_changed_quorum(self):
        old=self.snap(self.a);self.d.online=False
        self.assertIs(self.status("row","row"),Status.ALLOW)
        self.restore(self.a,old);self.d.online=True;self.c.online=False
        self.assertIs(self.status("column","col",T2,self.fresh()),Status.BLOCK)
        self.assertIs(self.status("common","common"),Status.ALLOW)

    def test_chosen_but_no_learn_reply_lost_one_rollback(self):
        old=self.snap(self.a);self.d.online=False
        def fail(cert): raise LostReply("after durable votes")
        self.assertIs(self.status("row","row",g=self.fresh(fail)),Status.UNKNOWN)
        self.assertTrue(all(n.readcert(1) is None for n in self.nodes[:3]))
        self.restore(self.a,old);self.d.online=True;self.c.online=False
        idle=self.fresh()
        self.assertIs(self.status("column","col",g=idle),Status.BLOCK)
        self.assertEqual(idle.audit("reader")["family"],[["row"]])

    def test_all_ordered_quorum_pairs_and_rollback_identities(self):
        # No certificate publication; recovery must preserve a durable accepted value.
        for off_before in range(4):
            for off_after in range(4):
                for rolled in range(4):
                    with self.subTest(before=off_before,after=off_after,rolled=rolled),TemporaryDirectory() as dp:
                        cfg,nodes=setup(dp)
                        old=nodes[rolled].path.read_bytes()
                        nodes[off_before].online=False
                        def fail(_): raise LostReply("chosen, unpublished")
                        g=Coordinator(cfg,nodes,fail)
                        self.assertIs(g.release(T1,"g1:row",("row",)).status,Status.UNKNOWN)
                        nodes[rolled].path.write_bytes(old)
                        for i,n in enumerate(nodes): n.online=i!=off_after
                        idle=Coordinator(cfg,nodes)
                        self.assertIs(idle.release(T2,"g1:col",("column",)).status,Status.BLOCK)
                        self.assertEqual(idle.audit("reader")["family"],[["row"]])

    def test_partial_votes_reconciled_without_refund(self):
        self.c.online=self.d.online=False
        # Simulate crash after phase 1 and one phase-2 accept; no result sent.
        b=(1,"1"*32);v=json.dumps({"kind":"reserve","credential":hashlib.sha256(T1.encode()).hexdigest(),
                                    "rid":"g1:row","fields":["row"]},sort_keys=True,separators=(",",":"))
        for n in (self.a,self.b): self.assertTrue(n.prepare(1,b)[0])
        self.assertIsNotNone(self.a.accept(1,b,v))
        self.c.online=True
        self.assertIs(self.status("column","col",g=self.fresh()),Status.BLOCK)

    def test_two_rollbacks_negative_control(self):
        olda,oldb=self.snap(self.a),self.snap(self.b);self.d.online=False
        first=self.g.release(T1,"g1:row",("row",))
        self.assertIs(first.status,Status.ALLOW)
        self.restore(self.a,olda);self.restore(self.b,oldb)
        self.d.online=True;self.c.online=False
        second=self.fresh().release(T2,"g1:col",("column",))
        self.assertIs(second.status,Status.ALLOW)
        observed=dict(first.payload+second.payload)
        self.assertEqual(len({w["identifier"] for w in WORLDS if all(w[f]==v for f,v in observed.items())}),1)
        self.c.online=True
        self.assertIs(self.status("common","conflict",g=self.fresh()),Status.UNKNOWN)

    def test_no_quorum_even_with_valid_historical_cert(self):
        self.assertIs(self.status("row","row"),Status.ALLOW)
        self.c.online=self.d.online=False
        self.assertIs(self.status("row","row"),Status.UNKNOWN)
        self.assertIs(self.status("column","col"),Status.UNKNOWN)
        self.assertIsNone(self.g.audit("reader"))
        self.assertIsNone(self.g.recover("fence",{"reader":1},{"reader":"KEEP"}))
        self.assertEqual(self.g.receipt_status(1,"reader","g1:row"),"UNKNOWN")
        self.c.online=True
        self.assertIs(self.status("column","col"),Status.BLOCK)

    def test_missing_node_not_recreated(self):
        self.a.path.unlink()
        self.assertIs(self.status("row","row"),Status.ALLOW)
        self.assertFalse(self.a.path.exists())

    def test_wrong_identity_file_nonmember(self):
        shutil.copyfile(self.a.path,self.b.path);self.c.online=False
        self.assertIs(self.status("row","row"),Status.UNKNOWN)
        self.c.online=True
        self.assertIs(self.status("row","row"),Status.ALLOW)

    def test_certificate_tamper_and_membership(self):
        self.assertIs(self.status("row","row"),Status.ALLOW)
        cert=self.a.readcert(1)
        self.assertTrue(self.cfg.valid(cert,1))
        cert["votes"].pop("A");cert["votes"].pop("B")
        self.assertFalse(self.cfg.valid(cert,1))
        with self.assertRaises(ValueError): self.a.learn(cert)
        with self.assertRaises(ValueError): Coordinator(self.cfg,(self.a,self.a,self.c,self.d))

    def test_genesis_digest_rejects_modified_config(self):
        with self.assertRaises(ValueError): Coordinator(replace(self.cfg,initial="{}"),self.nodes)
        with self.assertRaises(ValueError): Node(self.a.path,"A",replace(self.cfg,ticket=b"wrong"))

    def test_same_ballot_different_value_rejected(self):
        b=(1,"a"*32)
        self.a.prepare(1,b)
        self.assertIsNotNone(self.a.accept(1,b,'{"kind":"audit","scope":"reader"}'))
        self.assertIsNone(self.a.accept(1,b,'{"kind":"audit","scope":"other"}'))

    def test_scope_isolated_recovery_after_policy_change(self):
        for mode in ("KEEP","PREFIX","ENVELOPE"):
            with self.subTest(mode=mode),TemporaryDirectory() as dp:
                cfg,nodes=setup(dp,minimum=1);g=Coordinator(cfg,nodes)
                self.assertIs(self.status("identifier","id",g=g),Status.ALLOW)
                self.assertIsNotNone(g.policy("tighten",1,policy(2)))
                prefixes={"reader":["identifier"]} if mode=="PREFIX" else None
                self.assertIsNotNone(g.recover("recover",{"reader":1},{"reader":mode},prefixes))
                self.assertIs(self.status("common","a",g=g,gen=2),Status.UNKNOWN if mode=="ENVELOPE" else Status.BLOCK)
                self.assertIs(self.status("common","b",T3,g),Status.ALLOW)
                other=g.audit("other")
                self.assertEqual(other["generation"],1);self.assertEqual(other["family"],[["common"]])

    def test_targeted_fence_does_not_invalidate_other_receipt(self):
        x=self.g.prepare(T3,"g1:row",("row",))
        r=self.cfg.receiver("other").observe(x.envelope,wire(x.envelope.payload))
        self.assertIsNotNone(self.g.recover("fence",{"reader":1},{"reader":"KEEP"}))
        self.assertEqual(self.g.accept(r),"CONFIRMED")
        self.assertEqual(self.g.receipt_status(1,"other","g1:row"),"CONFIRMED")
        self.assertIs(self.status("column","col",T3),Status.BLOCK)

    def test_false_prefix_atomic(self):
        self.status("row","row")
        self.assertIsNone(self.g.recover("bad",{"reader":1,"other":1},{"reader":"KEEP","other":"PREFIX"},{"other":["row"]}))
        self.assertEqual(self.g.audit("reader")["generation"],1)
        self.assertEqual(self.g.audit("other")["generation"],1)
        self.assertIsNone(self.g.admin_readback("bad"))

    def test_keep_never_sharpens_family(self):
        self.status("row","row")
        self.g.recover("wide",{"reader":1},{"reader":"ENVELOPE"})
        before=self.g.audit("reader")["family"]
        self.g.recover("keep",{"reader":2},{"reader":"KEEP"})
        self.assertEqual(before,self.g.audit("reader")["family"])
        self.assertIs(self.status("column","mixed",gen=3),Status.UNKNOWN)

    def test_admin_lost_ack_reconcile_exact(self):
        def fail(cert): raise LostReply("admin ACK")
        g=self.fresh(fail)
        self.assertIsNone(g.recover("recover",{"reader":1},{"reader":"KEEP"}))
        idle=self.fresh()
        self.assertEqual(idle.recover("recover",{"reader":1},{"reader":"KEEP"})["generations"]["reader"],2)
        self.assertIsNone(idle.recover("recover",{"reader":1},{"reader":"ENVELOPE"}))
        self.assertIsNone(idle.recover("new",{"reader":1},{"reader":"KEEP"}))
        self.assertEqual(idle.admin_readback("recover")["generations"]["reader"],2)

    def test_old_receipt_and_reservation_after_fence(self):
        x=self.g.prepare(T1,"g1:row",("row",))
        r=self.cfg.receiver("reader").observe(x.envelope,wire(x.envelope.payload))
        self.assertEqual(self.g.accept(replace(r,signature="0"*64)),"REJECTED")
        self.assertEqual(self.g.accept(r),"CONFIRMED")
        self.assertEqual(self.g.accept(r),"CONFIRMED")
        self.g.recover("fence",{"reader":1},{"reader":"KEEP"})
        self.assertEqual(self.g.accept(r),"UNKNOWN")
        self.assertIs(self.status("row","row"),Status.UNKNOWN)
        self.assertIs(self.status("column","col",gen=2),Status.BLOCK)

    def test_policy_version_replay_unknown_charge_remains(self):
        self.status("row","row")
        self.assertIsNotNone(self.g.policy("v2",1,policy(2)))
        self.assertIs(self.status("row","row"),Status.UNKNOWN)
        self.assertIs(self.status("column","col"),Status.BLOCK)

    def test_exact_retry_same_envelope_and_field_conflict(self):
        x=self.g.prepare(T1,"g1:r",("row",));y=self.fresh().prepare(T2,"g1:r",("row",))
        self.assertEqual(x,y)
        self.assertIs(self.status("column","r"),Status.UNKNOWN)
        self.assertIs(self.status("column","c"),Status.BLOCK)

    def test_unknown_prior_and_malformed_inputs(self):
        self.assertIs(self.status("row","u",T4),Status.UNKNOWN)
        self.assertIs(self.g.release(T1,"g1:invalid",("row","row")).status,Status.UNKNOWN)
        self.assertIsNone(self.g.recover("bad",[],[]))
        self.assertIsNone(self.g.audit([]))
        self.assertIs(self.status("common","valid"),Status.ALLOW)

    def test_restart_reopens_all_acceptors(self):
        self.status("row","row")
        restarted=tuple(Node(n.path,n.identity,self.cfg) for n in self.nodes)
        g=Coordinator(self.cfg,restarted)
        self.assertIs(self.status("column","col",g=g),Status.BLOCK)
        self.assertEqual(g.audit("reader")["family"],[["row"]])

    def test_concurrent_conflicting_releases(self):
        gate=Barrier(2);out=[]
        def run(field):
            g=self.fresh();gate.wait();out.append(self.status(field,field,g=g))
        threads=[Thread(target=run,args=(f,)) for f in ("row","column")]
        for t in threads:t.start()
        for t in threads:t.join()
        self.assertEqual(len(out),2)
        self.assertLessEqual(out.count(Status.ALLOW),1)
        family=self.g.audit("reader")["family"]
        self.assertTrue(all(not {"row","column"}<=set(f) for f in family))

if __name__=="__main__": unittest.main()
