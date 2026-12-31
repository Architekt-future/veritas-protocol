"""A5 actual local SQLite controls; synthetic data, trusted one-time provisioning."""
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory
import hashlib,json,shutil,unittest
from threading import Barrier,Thread

from fixture import FIELDS,WORLDS
from guard import Status,Constraint
from guard_a1 import Policy,_json
from guard_a2 import wire
from guard_a4 import LostReply
from guard_a5 import genesis,provision_epoch,open_epoch,Lineage,META

T1="synthetic-channel-one-0001"
T2="synthetic-channel-two-0002"
T3="synthetic-channel-other-003"
T4="synthetic-channel-unknown-04"
def policy(v=1,minimum=2):
    return Policy(v,FIELDS,(Constraint(("identifier",),minimum),))
def setup(p,cap=8,actual=0,worlds=WORLDS,minimum=2):
    prior=tuple(range(len(worlds)))
    l=genesis(cap=cap,worlds=worlds,actual_index=actual,
          audiences={"reader":prior,"other":prior,"unknown":None},
          credentials={T1:"reader",T2:"reader",T3:"other",T4:"unknown"},
          policy=policy(minimum=minimum))
    provision_epoch(p,l)
    return l,open_epoch(p,l)
def rotate(p,lineage,g,members=None):
    cert=g.rotate(members)
    assert cert is not None
    n=lineage.advance(cert)
    provision_epoch(p,n)
    return n,open_epoch(p,n),cert

class A5Tests(unittest.TestCase):
    def setUp(self):
        d=TemporaryDirectory();self.addCleanup(d.cleanup);self.p=Path(d.name)
        self.l,self.g=setup(self.p)
    def r(self,field,rid="r",token=T1,g=None,gen=1):
        return (g or self.g).release(token,f"g{gen}:{rid}",(field,))

    def test_read_exhaustion_reserved_seal(self):
        with TemporaryDirectory() as dp:
            l,g=setup(dp,cap=4)
            for _ in range(4): self.assertIsNotNone(g.audit("reader"))
            self.assertIsNone(g.audit("reader"))
            self.assertIs(self.r("common",g=g).status,Status.UNKNOWN)
            n,h,cert=rotate(dp,l,g)
            self.assertEqual(cert["slot"],5)
            self.assertIs(self.r("common",g=h).status,Status.ALLOW)
            self.assertIs(self.r("common",g=g).status,Status.UNKNOWN)
            self.assertEqual(json.loads(n.current().initial)[META]["offset"],5)

    def test_charge_receipt_exact_replay_after_rotation(self):
        x=self.g.prepare(T1,"g1:row",("row",))
        receipt=self.l.receiver("reader").observe(x.envelope,wire(x.envelope.payload))
        n,h,_=rotate(self.p,self.l,self.g)
        self.assertEqual(h.prepare(T2,"g1:row",("row",)),x)
        self.assertEqual(h.accept(receipt),"CONFIRMED")
        self.assertEqual(h.receipt_status(1,"reader","g1:row"),"CONFIRMED")
        self.assertIs(self.r("column","col",T2,h).status,Status.BLOCK)
        self.assertIs(self.r("row","other",T3,h).status,Status.ALLOW)
        y=h.prepare(T1,"g1:const",("common",))
        self.assertGreater(json.loads(y.envelope.body)["seq"],json.loads(x.envelope.body)["seq"])

    def test_old_quorum_unavailable_roster_replaces_one_member(self):
        self.r("row");old=self.g.nodes[0];old.online=False
        n,h,cert=rotate(self.p,self.l,self.g,("A1","B0","C0","D0"))
        self.assertEqual(json.loads(n.current().initial)[META]["members"],["A1","B0","C0","D0"])
        self.assertIs(self.r("column","col",g=h).status,Status.BLOCK)
        self.assertIs(self.r("common","common",g=h).status,Status.ALLOW)
        self.assertFalse(n.current().valid(cert,cert["slot"]))

    def test_no_old_quorum_no_replacement(self):
        self.r("row");self.g.nodes[0].online=self.g.nodes[1].online=False
        self.assertIsNone(self.g.rotate(("A1","B1","C0","D0")))
        self.assertIsNone(self.g.audit("reader"))
        self.assertEqual(len(list(self.p.iterdir())),1)
        self.g.nodes[0].online=True
        n,h,_=rotate(self.p,self.l,self.g,("A0","B1","C0","D0"))
        self.assertIs(self.r("column","col",g=h).status,Status.BLOCK)

    def test_seal_ack_loss_one_rollback_changed_quorum(self):
        old=self.g.nodes[0].path.read_bytes()
        self.r("row");g=open_epoch(self.p,self.l)
        g.nodes[3].online=False
        def fail(_): raise LostReply("seal chosen before publish")
        g.after_votes=fail
        self.assertIsNone(g.rotate(("A1","B0","C0","D0")))
        # Original new roster must win even if retry asks for another.
        g.nodes[0].path.write_bytes(old)
        h=open_epoch(self.p,self.l);h.nodes[2].online=False
        cert=h.rotate(("A2","B0","C0","D0"));self.assertIsNotNone(cert)
        n=self.l.advance(cert)
        self.assertEqual(json.loads(n.current().initial)[META]["members"],["A1","B0","C0","D0"])
        provision_epoch(self.p,n);fresh=open_epoch(self.p,n)
        self.assertIs(self.r("column","col",g=fresh).status,Status.BLOCK)
        self.assertIs(self.r("common","old",g=h).status,Status.UNKNOWN)

    def test_all_ordered_seal_quorums_and_rollback_identities(self):
        for off_before in range(4):
            for off_after in range(4):
                for rolled in range(4):
                    with self.subTest(before=off_before,after=off_after,rolled=rolled),TemporaryDirectory() as dp:
                        l,g=setup(dp,cap=2);p=g.nodes[rolled].path;old=p.read_bytes()
                        self.assertIs(g.release(T1,"g1:row",("row",)).status,Status.ALLOW)
                        self.assertIsNotNone(g.audit("reader"))
                        g.nodes[off_before].online=False
                        def fail(_): raise LostReply("terminal chosen but unpublished")
                        g.after_votes=fail
                        self.assertIsNone(g.rotate(("X","B0","C0","D0")))
                        p.write_bytes(old)
                        h=open_epoch(dp,l);h.nodes[off_after].online=False
                        n,k,cert=rotate(dp,l,h,("Y","B0","C0","D0"))
                        self.assertEqual(cert["slot"],3)
                        self.assertEqual(json.loads(n.current().initial)[META]["members"][0],"X")
                        self.assertIs(k.release(T2,"g1:col",("column",)).status,Status.BLOCK)
                        self.assertIs(g.release(T1,"g1:old",("common",)).status,Status.UNKNOWN)

    def test_unlearned_normal_charge_adopted_before_seal(self):
        g=open_epoch(self.p,self.l)
        def fail(_): raise LostReply("normal chosen before publish")
        g.after_votes=fail
        self.assertIs(self.r("row",g=g).status,Status.UNKNOWN)
        n,h,cert=rotate(self.p,self.l,self.g)
        self.assertEqual(cert["slot"],2)
        self.assertIs(self.r("column","col",g=h).status,Status.BLOCK)

    def test_stale_epoch_cannot_fresh_read_or_replay(self):
        x=self.g.prepare(T1,"g1:row",("row",));self.assertIs(x.decision.status,Status.ALLOW)
        n,h,_=rotate(self.p,self.l,self.g)
        old=open_epoch(self.p,self.l)
        self.assertIs(old.prepare(T1,"g1:row",("row",)).decision.status,Status.UNKNOWN)
        self.assertIsNone(old.audit("reader"))
        self.assertIs(self.r("column","old",g=old).status,Status.UNKNOWN)
        self.assertIs(self.r("column","new",g=h).status,Status.BLOCK)

    def test_repeated_same_identity_rollback_old_epoch_fence(self):
        a=self.g.nodes[0];old=a.path.read_bytes()
        self.r("row")
        n,h,_=rotate(self.p,self.l,self.g)
        for i in range(2):
            a.path.write_bytes(old);g=open_epoch(self.p,self.l);g.nodes[3-i].online=False
            self.assertIs(self.r("column",f"stale{i}",g=g).status,Status.UNKNOWN)
            self.assertIsNotNone(g.rotate()) # historical terminal proof only
        self.assertIs(self.r("column","new",g=h).status,Status.BLOCK)

    def test_seal_same_cert_on_repeated_proposal(self):
        cert=self.g.rotate(("A1","B0","C0","D0"))
        cert2=open_epoch(self.p,self.l).rotate(("A2","B0","C0","D0"))
        self.assertEqual(cert,cert2)
        self.assertEqual(self.l.advance(cert).current(),self.l.advance(cert2).current())

    def test_roster_validation_no_mutation(self):
        self.assertIsNone(self.g.rotate(("A","A","B","C")))
        self.assertIs(self.r("row").status,Status.ALLOW)

    def test_tampered_seal_and_wrong_lineage_rejected(self):
        cert=self.g.rotate()
        bad=json.loads(_json(cert));cmd=json.loads(bad["value"])
        cmd["snapshot"]["family"]["reader"]=[["identifier"]];bad["value"]=_json(cmd)
        with self.assertRaises(ValueError): self.l.advance(bad)
        bad=json.loads(_json(cert));bad["votes"].pop("A");bad["votes"].pop("B")
        with self.assertRaises(ValueError): self.l.advance(bad)
        n=self.l.advance(cert)
        with self.assertRaises(ValueError): n.advance(cert)

    def test_no_silent_recreate_missing_new_member(self):
        n,h,_=rotate(self.p,self.l,self.g)
        victim=h.nodes[0].path;victim.unlink()
        with self.assertRaises(FileExistsError): provision_epoch(self.p,n)
        h=open_epoch(self.p,n)
        self.assertIs(self.r("row",g=h).status,Status.ALLOW)
        self.assertFalse(victim.exists())

    def test_seal_proof_can_be_retrieved_with_less_than_quorum(self):
        cert=self.g.rotate()
        self.g.nodes[1].online=self.g.nodes[2].online=self.g.nodes[3].online=False
        self.assertEqual(self.g.rotate(),cert) # historical proof, not fresh authority
        self.assertIsNone(self.g.audit("reader"))
        self.assertIs(self.r("row",g=self.g).status,Status.UNKNOWN)

    def test_duplicate_provisioning_domain_negative_control(self):
        # A second base location breaks the trusted one-time provisioning assumption.
        # It is deliberately out of contract, not tolerated or silently claimed safe.
        with TemporaryDirectory() as dp:
            n,h,_=rotate(self.p,self.l,self.g)
            first=self.r("row",g=h)
            provision_epoch(dp,n)
            clone=open_epoch(dp,n)
            second=self.r("column","col",g=clone)
            self.assertIs(first.status,Status.ALLOW)
            self.assertIs(second.status,Status.ALLOW)
            seen=dict(first.payload+second.payload)
            self.assertEqual(len({w["identifier"] for w in WORLDS if all(w[f]==v for f,v in seen.items())}),1)

    def test_partial_provisioning_hold(self):
        cert=self.g.rotate();n=self.l.advance(cert)
        from guard_a4 import Node
        cfg=n.current();p=self.p/cfg.binding.epoch;p.mkdir()
        Node.create(p/"A.db","A",cfg);Node.create(p/"B.db","B",cfg)
        with self.assertRaises(FileExistsError): provision_epoch(self.p,n)
        g=open_epoch(self.p,n)
        self.assertIs(self.r("common",g=g).status,Status.UNKNOWN)
        self.assertIsNone(g.rotate())

    def test_old_files_archive_loss_after_new_activation(self):
        self.r("row")
        n,h,_=rotate(self.p,self.l,self.g)
        shutil.rmtree(self.p/self.l.current().binding.epoch)
        reconstructed=Lineage(self.l.root,tuple(n.proofs))
        h=open_epoch(self.p,reconstructed)
        self.assertIs(self.r("column","col",g=h).status,Status.BLOCK)
        self.assertIs(self.r("common","common",g=h).status,Status.ALLOW)
        self.assertIs(self.r("row","old",g=open_epoch(self.p,self.l)).status,Status.UNKNOWN)

    def test_targeted_scope_and_policy_history_across_checkpoint(self):
        with TemporaryDirectory() as dp:
            l,g=setup(dp,cap=12,minimum=1)
            self.assertIs(self.r("identifier",g=g).status,Status.ALLOW)
            b=g.prepare(T3,"g1:other",("row",))
            receipt=l.receiver("other").observe(b.envelope,wire(b.envelope.payload))
            self.assertIsNotNone(g.policy("tighten",1,policy(2)))
            self.assertIsNotNone(g.recover("recover",{"reader":1},{"reader":"ENVELOPE"}))
            before=g.audit("reader");other=g.audit("other")
            n,h,_=rotate(dp,l,g)
            self.assertEqual(h.audit("reader"),before)
            self.assertEqual(h.audit("other"),other)
            self.assertIs(self.r("common","old",g=h).status,Status.UNKNOWN)
            self.assertIs(self.r("common","new",g=h,gen=2).status,Status.UNKNOWN)
            self.assertIs(self.r("common","intact",T3,h).status,Status.ALLOW)
            self.assertEqual(h.accept(receipt),"CONFIRMED")
            self.assertEqual(h.admin_readback("recover")["generations"]["reader"],2)

    def test_admin_idempotency_after_checkpoint(self):
        x=self.g.recover("op",{"reader":1},{"reader":"KEEP"})
        n,h,_=rotate(self.p,self.l,self.g)
        self.assertEqual(h.recover("op",{"reader":1},{"reader":"KEEP"}),x)
        self.assertIsNone(h.recover("op",{"reader":1},{"reader":"ENVELOPE"}))
        self.assertIsNone(h.recover("new",{"reader":1},{"reader":"KEEP"}))
        self.assertEqual(h.audit("reader")["generation"],2)

    def test_repeated_rotations_only_active_slots_bounded(self):
        with TemporaryDirectory() as dp:
            l,g=setup(dp,cap=3)
            self.r("row",g=g)
            for i in range(6):
                g.audit("reader");g.audit("reader")
                self.assertIsNone(g.audit("reader"))
                l,g,c=rotate(dp,l,g)
                self.assertEqual(c["slot"],4)
                self.assertIs(self.r("column",f"complement{i}",g=g).status,Status.BLOCK)
            self.assertEqual(len(l.proofs),6)
            self.assertEqual(json.loads(l.current().initial)[META]["offset"],24)

    def test_two_competing_rotators(self):
        gate=Barrier(2);out=[]
        def run(m):
            g=open_epoch(self.p,self.l);gate.wait();out.append(g.rotate(m))
        a=Thread(target=run,args=(("X","B0","C0","D0"),))
        b=Thread(target=run,args=(("Y","B0","C0","D0"),))
        a.start();b.start();a.join();b.join()
        accepted=[c for c in out if c is not None]
        self.assertTrue(accepted)
        terminal=open_epoch(self.p,self.l).rotate()
        self.assertTrue(all(c["value"]==terminal["value"] for c in accepted))

    def test_inflight_old_response_after_seal_boundary(self):
        # A4's known physical delivery gap is not claimed solved by A5.
        outcome=[]
        def nested(_):
            outcome.append(open_epoch(self.p,self.l).rotate())
        g=open_epoch(self.p,self.l,after_votes=nested)
        x=g.prepare(T1,"g1:late",("row",))
        self.assertIs(x.decision.status,Status.ALLOW)
        self.assertIsNotNone(outcome[0])
        n=self.l.advance(outcome[0]);provision_epoch(self.p,n);h=open_epoch(self.p,n)
        self.assertIs(self.r("column","col",g=h).status,Status.BLOCK)
        self.assertIs(self.r("row","old",g=g).status,Status.UNKNOWN)

    def test_two_intersection_rollback_can_fork_epoch_outside_contract(self):
        a,b,c,d=self.g.nodes;old_a,old_b=a.path.read_bytes(),b.path.read_bytes()
        d.online=False
        first=self.g.rotate(("X","B0","C0","D0"));self.assertIsNotNone(first)
        a.path.write_bytes(old_a);b.path.write_bytes(old_b);d.online=True;c.online=False
        second=self.g.rotate(("Y","B0","C0","D0"));self.assertIsNotNone(second)
        self.assertNotEqual(first["value"],second["value"])
        l1,l2=self.l.advance(first),self.l.advance(second)
        provision_epoch(self.p,l1);provision_epoch(self.p,l2)
        r1=self.r("row",g=open_epoch(self.p,l1));r2=self.r("column",g=open_epoch(self.p,l2))
        self.assertIs(r1.status,Status.ALLOW);self.assertIs(r2.status,Status.ALLOW)
        seen=dict(r1.payload+r2.payload)
        self.assertEqual(len({w["identifier"] for w in WORLDS if all(w[f]==v for f,v in seen.items())}),1)
        c.online=True;self.assertIsNone(self.g.rotate())

if __name__=="__main__": unittest.main()
