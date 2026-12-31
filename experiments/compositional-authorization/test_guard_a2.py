"""A2 authored offline controls. All records are synthetic."""
from dataclasses import replace
from itertools import product, combinations
import json
from pathlib import Path
import shutil
import sqlite3
import tempfile
from threading import Barrier, Thread
import unittest
from unittest.mock import patch

from fixture import WORLDS, FIELDS
from guard import Constraint, Status
from guard_a1 import DurableGuard, Policy
from guard_a2 import Authority, Adapter, Receipt, wire, mac

T1 = "synthetic-channel-one-0001"
T2 = "synthetic-channel-two-0002"
T3 = "synthetic-channel-other-003"


def authority(actual=0, worlds=WORLDS, fields=FIELDS, minimum=2, prior="all", two=False):
    if prior == "all":
        prior = tuple(range(len(worlds)))
    scopes = {"reader": prior}
    credentials = {T1: "reader", T2: "reader"}
    if two:
        scopes["other"] = tuple(range(len(worlds)))
        credentials[T3] = "other"
    return Authority(worlds=worlds, actual_index=actual, audiences=scopes,
                     credentials=credentials,
                     policy=Policy(1, tuple(fields), (Constraint(("identifier",), minimum),)))


class A2Tests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.a = authority(two=True)
        self.g = Adapter.attach(self.root / "cache.db", self.a, self.a.binding)
        self.reader = self.a.receiver("reader")

    def get(self, name, fields, token=T1):
        return self.g.prepare(token, name, fields)

    def test_positive_and_complement(self):
        row = self.get("r", ("row",))
        self.assertEqual(row.decision.status, Status.ALLOW)
        self.assertEqual(self.get("c", ("column",), T2).decision.status, Status.BLOCK)
        self.assertEqual(self.get("same", ("row", "common")).decision.status, Status.ALLOW)
        self.assertEqual(self.get("fresh", ("common",)).decision.status, Status.ALLOW)
        self.assertEqual(self.get("other", ("column",), T3).decision.status, Status.ALLOW)

    def test_lost_partial_full_receipts(self):
        r = self.get("r", ("row",)).envelope
        self.assertIsNone(self.reader.observe(r, b""))
        self.assertIsNone(self.reader.observe(r, wire(r.payload)[:-1]))
        self.assertIsNone(self.reader.observe(r, b"not the reserved payload"))
        self.assertFalse(self.g.accept(True))
        receipt = self.reader.observe(r, wire(r.payload))
        self.assertTrue(self.g.accept(receipt))
        self.assertEqual(self.a.audit("reader")["confirmed"], ("r",))
        before = self.a.audit("reader")["head"]
        self.assertTrue(self.g.accept(receipt))
        self.assertEqual(self.a.audit("reader")["head"], before)
        self.assertEqual(self.get("c", ("column",)).decision.status, Status.BLOCK)

    def test_receipt_binding_and_auth(self):
        r = self.get("r", ("row",)).envelope
        rc = self.reader.observe(r, wire(r.payload))
        self.assertIsNone(self.a.receiver("other").observe(r, wire(r.payload)))
        self.assertIsNone(self.reader.observe(replace(r, ticket="0" * 64), wire(r.payload)))
        self.assertFalse(self.g.accept(replace(rc, signature="0" * 64)))
        for key, value in (("scope","other"), ("request_id","s"), ("epoch","old"),
                           ("genesis","old"), ("seq",999), ("version",2),
                           ("fields",["column"]), ("payload_sha256","0"*64)):
            b = json.loads(rc.body); b[key] = value
            self.assertFalse(self.g.accept(Receipt(json.dumps(b, sort_keys=True, separators=(",",":")), rc.signature)))
        self.assertEqual(self.a.audit("reader")["confirmed"], ())
        self.assertTrue(self.g.accept(rc))

    def test_false_completion_negative_control_all_worlds(self):
        # Reproduce A1's condition: row sent but lost. A2 rejects bool/forged receipt,
        # and even a genuine completed receipt cannot change fresh status decisions.
        for actual in range(4):
            a = authority(actual)
            g = Adapter.attach(self.root / f"false-{actual}.db", a, a.binding)
            r = g.prepare(T1, "r", ("row",))
            self.assertEqual(r.decision.status, Status.ALLOW)
            self.assertFalse(g.accept(True))
            self.assertFalse(g.accept(Receipt(r.envelope.body, "0"*64)))
            self.assertEqual(g.release(T2,"c",("column",)).status, Status.BLOCK)
            self.assertEqual(g.release(T2,"harmless",("common",)).status, Status.ALLOW)
            self.assertTrue(g.accept(a.receiver("reader").observe(r.envelope, wire(r.envelope.payload))))
            self.assertEqual(g.release(T2,"c2",("column",)).status, Status.BLOCK)

    def test_dishonest_trusted_signer_cannot_expand_disclosure(self):
        # Outside receipt-evidence assumption: operator-level signer lies.
        # It can falsify audit confidence, but has no authorization leverage.
        r = self.get("lost", ("row",)).envelope
        lie = Receipt(r.body, mac(self.reader._receipt_key, "complete-v1", r.body))
        self.assertTrue(self.g.accept(lie))
        self.assertEqual(self.a.audit("reader")["confirmed"], ("lost",))
        self.assertEqual(self.get("complement", ("column",)).decision.status, Status.BLOCK)
        self.assertEqual(self.get("harmless", ("common",)).decision.status, Status.ALLOW)

    def test_corrupted_authority_chain_fails_closed(self):
        self.get("r", ("row",))
        body, tip = self.a._events[-1]
        self.a._events[-1] = (body + " ", tip)
        self.assertEqual(self.get("fresh", ("common",)).decision.status, Status.UNKNOWN)

    def test_real_old_sqlite_backup_reconciles(self):
        backup = self.root / "backup.db"
        shutil.copyfile(self.g.path, backup)
        self.assertEqual(self.get("row", ("row",)).decision.status, Status.ALLOW)
        self.assertEqual(self.get("column", ("column",)).decision.status, Status.BLOCK)
        self.assertEqual(sqlite3.connect(backup).execute("PRAGMA integrity_check").fetchone()[0], "ok")
        shutil.copyfile(backup, self.g.path)
        restarted = Adapter(self.g.path, self.a, self.a.binding)
        self.assertEqual(restarted.release(T2, "column", ("column",)).status, Status.BLOCK)
        self.assertEqual(restarted.release(T2, "harmless", ("common",)).status, Status.ALLOW)
        with sqlite3.connect(self.g.path) as db:
            self.assertEqual(db.execute("SELECT seq,tip FROM checkpoint").fetchone(), self.a.audit("reader")["head"])

    def test_parallel_cache_files_share_authority(self):
        second = Adapter.attach(self.root / "other.db", self.a, self.a.binding)
        gate = Barrier(2); statuses = []
        def contender(adapter, token, name, fields):
            gate.wait()
            statuses.append(adapter.release(token, name, fields).status)
        th = [Thread(target=contender,args=(self.g,T1,"r",("row",))),
              Thread(target=contender,args=(second,T2,"c",("column",)))]
        for t in th: t.start()
        for t in th: t.join()
        self.assertCountEqual(statuses, (Status.ALLOW, Status.BLOCK))
        self.assertEqual(len(self.a.audit("reader")["reservations"]), 1)

    def test_cache_corrupt_missing_and_future(self):
        for seq, tip in ((0,"wrong"), (99, "wrong")):
            with sqlite3.connect(self.g.path) as db:
                db.execute("UPDATE checkpoint SET seq=?,tip=?", (seq,tip))
            self.assertEqual(self.get("r", ("row",)).decision.status, Status.UNKNOWN)
        self.g.path.unlink()
        self.assertEqual(self.get("r", ("row",)).decision.status, Status.UNKNOWN)
        self.assertEqual(self.a.audit("reader")["reservations"], ())

    def test_wrong_authority_epoch_cannot_reset(self):
        self.get("r", ("row",))
        replacement = authority(two=True)
        self.assertNotEqual(replacement.binding.epoch, self.a.binding.epoch)
        wrong = Adapter(self.g.path, replacement, self.a.binding)
        self.assertEqual(wrong.release(T2,"c",("column",)).status, Status.UNKNOWN)
        with self.assertRaises(ValueError):
            Adapter.attach(self.root / "new.db", replacement, self.a.binding)
        # Reattach a missing cache only to the same pinned authority.
        self.g.path.unlink()
        new = Adapter.attach(self.g.path, self.a, self.a.binding)
        self.assertEqual(new.release(T2,"c",("column",)).status, Status.BLOCK)

    def test_authority_offline_no_local_fallback(self):
        self.get("r", ("row",))
        self.a.set_online(False)
        self.assertEqual(self.get("fresh", ("common",)).decision.status, Status.UNKNOWN)
        self.assertEqual(self.get("c", ("column",)).decision.status, Status.UNKNOWN)
        self.assertEqual(self.get("r", ("row",)).decision.status, Status.UNKNOWN)
        self.a.set_online(True)
        self.assertEqual(self.get("fresh", ("common",)).decision.status, Status.ALLOW)
        self.assertEqual(self.get("c", ("column",)).decision.status, Status.BLOCK)

    def test_commit_then_cache_failure_exact_retry(self):
        real = self.g._reconcile
        calls = 0
        def fail_after():
            nonlocal calls
            calls += 1
            if calls == 2:
                raise sqlite3.OperationalError("synthetic postcommit cache failure")
            return real()
        with patch.object(self.g, "_reconcile", side_effect=fail_after):
            denied = self.get("r", ("row",))
        self.assertEqual(denied.decision.status, Status.UNKNOWN)
        self.assertIsNone(denied.envelope)
        self.assertEqual(self.a.audit("reader")["reservations"], ("r",))
        self.assertEqual(self.get("c", ("column",)).decision.status, Status.BLOCK)
        retry = self.get("r", ("row",))
        self.assertEqual(retry.decision.status, Status.ALLOW)
        self.assertEqual(self.a.audit("reader")["reservations"], ("r",))
        self.assertEqual(self.get("r", ("common",)).decision.status, Status.UNKNOWN)

    def test_policy_bump_safe_progress_32(self):
        old = self.get("r", ("row",)).envelope
        self.g.policy(Policy(2, FIELDS, (Constraint(("identifier",), 2),)))
        self.assertEqual(self.get("r", ("row",)).decision.status, Status.UNKNOWN)
        for i in range(32):
            self.assertEqual(self.get(f"fresh-{i}", ("common",)).decision.status, Status.ALLOW)
        self.assertEqual(self.get("c", ("column",)).decision.status, Status.BLOCK)
        self.assertTrue(self.g.accept(self.reader.observe(old, wire(old.payload))))
        self.g.policy(Policy(3, FIELDS, (Constraint(("identifier",), 3),)))
        self.assertEqual(self.get("blocked", ("common",)).decision.status, Status.BLOCK)
        self.g.policy(Policy(4, FIELDS, (Constraint(("identifier",), 1),)))
        self.assertEqual(self.get("explicitly-relaxed", ("column",)).decision.status, Status.ALLOW)

    def test_unknown_prior_and_bad_auth(self):
        a = authority(prior=None)
        g = Adapter.attach(self.root / "unknown.db", a, a.binding)
        self.assertEqual(g.release(T1, "r", ("common",)).status, Status.UNKNOWN)
        self.assertEqual(self.get("r", ("row",), "bad").decision.status, Status.UNKNOWN)
        self.assertEqual(self.get("r", ("missing",)).decision.status, Status.UNKNOWN)
        self.assertEqual(self.get("r", ("row","row")).decision.status, Status.UNKNOWN)

    def test_receipts_deliberately_never_expand_policy_even_when_honest(self):
        # Asymmetric world cells: A has 2+2 distinct IDs, B has 2+1.
        # A1 can condition on confirmed A; A2 globally denies the extra field.
        worlds = tuple(dict(row=r,column=c,identifier=f"{r}{c}{i}",common="same")
                       for r,c,n in (("A","X",2),("A","Y",2),("B","X",2),("B","Y",1)) for i in range(n))
        a = authority(worlds=worlds)
        g = Adapter.attach(self.root / "asym.db",a,a.binding)
        r = g.prepare(T1,"r",("row",)).envelope
        self.assertTrue(g.accept(a.receiver("reader").observe(r,wire(r.payload))))
        self.assertEqual(g.release(T1,"c",("column",)).status, Status.BLOCK)
        a1 = DurableGuard.create(self.root/"a1.db", worlds=worlds, actual_index=0,
                                  audiences={"reader":tuple(range(len(worlds)))}, credentials={T1:"reader"},
                                  policy=Policy(1,FIELDS,(Constraint(("identifier",),2),)))
        self.assertEqual(a1.release(T1,"r",("row",)).status,Status.ALLOW)
        a1._operator_delivery("reader","r",complete=True)
        self.assertEqual(a1.release(T1,"c",("column",)).status,Status.ALLOW)

    def test_documented_boundary_whole_authority_rollback(self):
        # Negative control: privileged snapshot of *all* authority state defeats the
        # trust assumption. This must not be mistaken for an in-contract defense.
        saved = list(self.a._events)
        self.get("r", ("row",))
        # Restore both authority and local checkpoint using a genuine old ancestor.
        self.a._events = saved
        with sqlite3.connect(self.g.path) as db:
            db.execute("UPDATE checkpoint SET seq=?,tip=?", self.a._head())
        self.assertEqual(self.get("c", ("column",)).decision.status, Status.ALLOW)

    def test_derived_and_known_prior(self):
        from guard_a1 import Derived
        d = Derived("group", ("row",), {(r,): r for r in ("amber","green")})
        a = Authority(worlds=WORLDS,actual_index=0,derived=(d,),
                      audiences={"reader":(0,1)},credentials={T1:"reader"},
                      policy=Policy(1,FIELDS+("group",),(Constraint(("identifier",),2),)))
        g = Adapter.attach(self.root/"derived.db",a,a.binding)
        self.assertEqual(g.release(T1,"r",("group",)).status,Status.ALLOW)
        self.assertEqual(g.release(T1,"x",("column",)).status,Status.BLOCK)

    def test_all_world_matrix(self):
        # Direct authority-only oracle matrix: independent definition by pairs
        # of compatible worlds (distinct protected identifier count), no cache IO.
        worlds = WORLDS + (dict(WORLDS[0]),)
        checks = 0
        for n in range(1,len(worlds)+1):
            for prior in combinations(range(len(worlds)),n):
                for actual in prior:
                    for minimum in (1,2,3,4):
                        for fields in (("row",),("column",),("common",),("identifier",),
                                       ("row","column"),("row","common"),("column","common"),("missing",)):
                            a=authority(actual,worlds,minimum=minimum,prior=prior)
                            if fields == ("missing",): expected=Status.UNKNOWN
                            else:
                                expected=Status.ALLOW if all(
                                    len({worlds[j]["identifier"] for j in prior
                                         if all(worlds[j][f]==worlds[i][f] for f in fields)}) >= minimum
                                    for i in prior) else Status.BLOCK
                            with a._transaction(a.binding):
                                result=a._prepare(T1,"r",fields).decision
                            self.assertEqual(result.status,expected)
                            if expected is Status.ALLOW:
                                self.assertEqual(result.payload,tuple((f,worlds[actual][f]) for f in fields))
                            else: self.assertEqual(result.payload,())
                            checks+=1
        self.assertEqual(checks,2560)


if __name__ == "__main__":
    unittest.main()
