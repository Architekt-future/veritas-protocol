"""A3 offline durable recovery-reference lab, not production security.
A separate trusted SQLite witness is the commit gate. Primary/checkpoints are
disposable replicas. Witness itself must be non-rolled-back and independently
survive; same-machine files are NOT proof of independent fault domains.
"""
from __future__ import annotations

from contextlib import contextmanager
from itertools import combinations
import hashlib
import hmac
import json
import os
from pathlib import Path
import secrets
import sqlite3

from guard import Decision, Status
from guard_a1 import _build_model, _policy_dict, _project, _invariant, _json, _name, _token_digest, _ID
from guard_a2 import Binding, Envelope, Receipt, Receiver, Prepared, NO, BLOCK, digest, wire, mac


ERRORS=(sqlite3.Error,OSError,ValueError,TypeError,KeyError,AttributeError,IndexError,OverflowError)
MAX_FIELDS=10


def pack(family):
    return sorted((sorted(f) for f in set(map(frozenset,family))),key=lambda f:(len(f),f))


def powerset(fields):
    seq=tuple(sorted(fields))
    return {frozenset(c) for n in range(len(seq)+1) for c in combinations(seq,n)}


def safe(model, prior, fields, policy):
    if prior is None:
        return False
    cells={}
    for i in prior:
        cells.setdefault(_project(model["worlds"],i,tuple(sorted(fields))),[]).append(i)
    return bool(cells) and all(_invariant(model["worlds"],v,policy) for v in cells.values())


def decide(model, prior, family, fields, policy):
    if prior is None or not family:
        return Status.UNKNOWN
    if not set(fields)<=set(policy["allowed"]):
        return Status.BLOCK
    outcomes={safe(model,prior,set(f)|set(fields),policy) for f in family}
    if outcomes=={True}: return Status.ALLOW
    if outcomes=={False}: return Status.BLOCK
    return Status.UNKNOWN


def epoch_id(gen,rid):
    return isinstance(rid,str) and _ID.fullmatch(rid) and rid.startswith(f"g{gen}:") and len(rid)>len(f"g{gen}:")


def _exclusive(path):
    fd=os.open(path,os.O_CREAT|os.O_EXCL|os.O_WRONLY,0o600)
    os.close(fd)


@contextmanager
def tx(path):
    c=sqlite3.connect(Path(path).resolve().as_uri()+"?mode=rw",uri=True,timeout=3.0,isolation_level=None)
    try:
        c.execute("PRAGMA synchronous=FULL")
        c.execute("BEGIN IMMEDIATE")
        yield c
        c.commit()
    except BaseException:
        c.rollback();raise
    finally:
        c.close()


class Witness:
    """Trusted independent durable SQLite *projection/commit gate*.

    Explicit singleton bootstrap; no open-or-create/fallback. Root replacement,
    coherent rollback of this file, hostile DB/kernel and actual fault-domain
    independence are unresolved external assumptions. A process restart with
    this same file, expected binding and trusted filesystem preserves state.
    """
    def __init__(self,path):
        self.path=Path(path).resolve()

    @classmethod
    def create(cls,path,*,worlds,actual_index,audiences,credentials,policy,derived=()):
        model=_build_model(worlds,actual_index,tuple(derived),audiences,credentials)
        if len(model["worlds"][0])>MAX_FIELDS:
            raise ValueError("finite lab field limit")
        pd=_policy_dict(policy,set(model["worlds"][0]))
        if pd["version"]!=1: raise ValueError("bootstrap version")
        genesis=digest(wire((model,pd)))
        binding=Binding(secrets.token_hex(32),genesis)
        w=cls(path);_exclusive(w.path)
        s={"epoch":binding.epoch,"genesis":genesis,"model":model,"genesis_policy":pd,
           "policy":pd,"fixed_history":True,"generation":1,"seq":0,
           "family":{a:None if p is None else [[]] for a,p in model["audiences"].items()},
           "reservations":{a:{} for a in model["audiences"]},"admin":{},
           "ticket":secrets.token_hex(32),"receipts":{a:secrets.token_hex(32) for a in model["audiences"]}}
        with tx(w.path) as c:
            c.execute("CREATE TABLE state (id INTEGER PRIMARY KEY CHECK(id=1), body TEXT NOT NULL, body_sha256 TEXT NOT NULL)")
            body=_json(s)
            c.execute("INSERT INTO state VALUES(1,?,?)",(body,digest(body.encode("ascii"))))
        return w,binding

    @contextmanager
    def _transaction(self,binding,generation=None):
        with tx(self.path) as c:
            row=c.execute("SELECT body,body_sha256 FROM state WHERE id=1").fetchone()
            if row is None or digest(row[0].encode("ascii"))!=row[1]:
                raise ValueError("missing or corrupted witness projection")
            s=json.loads(row[0])
            if digest(wire((s["model"],s["genesis_policy"])))!=s["genesis"]:
                raise ValueError("genesis model mismatch")
            if (s["epoch"],s["genesis"])!=(binding.epoch,binding.genesis):
                raise ValueError("witness binding mismatch")
            if generation is not None and s["generation"]!=generation:
                raise ValueError("fenced generation")
            before=_json(s)
            yield s
            after=_json(s)
            if after!=before:
                c.execute("UPDATE state SET body=?,body_sha256=? WHERE id=1",(after,digest(after.encode("ascii"))))

    @staticmethod
    def _position(s):
        return {"generation":s["generation"],"seq":s["seq"],"version":s["policy"]["version"]}

    def position(self,binding):
        """Private operator readback; not recipient-visible metadata."""
        with self._transaction(binding) as s:
            return self._position(s)

    def receiver(self,binding,scope):
        with self._transaction(binding) as s:
            return Receiver(scope,binding,bytes.fromhex(s["ticket"]),bytes.fromhex(s["receipts"][scope]))

    @staticmethod
    def _envelope(s,scope,rid,event):
        fields=event["fields"]
        payload=tuple(zip(fields,_project(s["model"]["worlds"],s["model"]["actual"],fields)))
        body=_json({"epoch":s["epoch"],"genesis":s["genesis"],"generation":s["generation"],
                    "scope":scope,"request_id":rid,"seq":event["seq"],"version":event["version"],
                    "fields":fields,"payload_sha256":digest(wire(payload))})
        return Envelope(body,payload,mac(bytes.fromhex(s["ticket"]),"ticket-v1",body))

    def _prepare(self,s,token,rid,fields):
        d=_token_digest(token); gen=s["generation"]
        if (d is None or not epoch_id(gen,rid) or not isinstance(fields,(tuple,list)) or not fields
                or any(not _name(f) for f in fields) or len(set(fields))!=len(fields)):
            return NO
        scope=s["model"]["credentials"].get(d)
        if scope is None or not set(fields)<=set(s["model"]["worlds"][0]): return NO
        prior=s["model"]["audiences"][scope]; fam=s["family"][scope]
        if prior is None or fam is None: return NO
        old=s["reservations"][scope].get(rid)
        if old is not None:
            if old["version"]!=s["policy"]["version"] or old["fields"]!=list(fields): return NO
            env=self._envelope(s,scope,rid,old)
            return Prepared(Decision(Status.ALLOW,env.payload),env)
        status=decide(s["model"],prior,fam,fields,s["policy"])
        if status is not Status.ALLOW: return Prepared(Decision(status))
        # All candidate histories grow, including any not delivered yet. Scope
        # and generation pinned in same durable transaction as reservation.
        s["family"][scope]=pack(set(f)|set(fields) for f in fam)
        s["seq"]+=1
        event={"fields":list(fields),"version":s["policy"]["version"],"seq":s["seq"],"confirmed":False}
        s["reservations"][scope][rid]=event
        env=self._envelope(s,scope,rid,event)
        return Prepared(Decision(Status.ALLOW,env.payload),env)

    def _accept(self,s,receipt):
        if not isinstance(receipt,Receipt): return "REJECTED"
        try:
            b=json.loads(receipt.body)
            if b["generation"]!=s["generation"]: return "UNKNOWN"
            scope,rid=b["scope"],b["request_id"]
            event=s["reservations"].get(scope,{}).get(rid)
            if event is None: return "UNKNOWN"
            env=self._envelope(s,scope,rid,event)
            sig=mac(bytes.fromhex(s["receipts"][scope]),"complete-v1",receipt.body)
            if env.body!=receipt.body or not hmac.compare_digest(sig,receipt.signature): return "REJECTED"
            if not event["confirmed"]:
                event["confirmed"]=True;s["seq"]+=1
            return "CONFIRMED"
        except ERRORS:
            return "REJECTED"

    def receipt_status(self,binding,generation,scope,rid):
        """Private exact reservation readback; never recipient status channel."""
        try:
            with self._transaction(binding,generation) as s:
                e=s["reservations"].get(scope,{}).get(rid)
                return "UNKNOWN" if e is None else ("CONFIRMED" if e["confirmed"] else "RESERVED")
        except ERRORS:
            return "UNKNOWN"

    def _admin(self,binding,opid,expected,body,mutate):
        if not isinstance(opid,str) or not _ID.fullmatch(opid):
            raise ValueError("bad operation id")
        request=_json({"expected":expected,"action":body})
        with self._transaction(binding) as s:
            old=s["admin"].get(opid)
            if old:
                if old["request"]!=request: raise ValueError("operation id conflict")
                return dict(old["outcome"]) # historical outcome, not current lease
            if s["generation"]!=expected: raise ValueError("fenced admin")
            mutate(s)
            s["seq"]+=1
            outcome=self._position(s)
            s["admin"][opid]={"request":request,"outcome":outcome}
            return dict(outcome)

    def policy(self,binding,opid,expected,policy):
        # Encode action using exact policy fields; validate against live schema
        # in transaction. Same ID can reconcile after result/ACK loss.
        body={"kind":"policy","version":policy.version,"allowed":list(policy.allowed_fields),
              "constraints":[{"fields":list(r.fields),"minimum":r.minimum_distinct} for r in policy.constraints]}
        def update(s):
            p=_policy_dict(policy,set(s["model"]["worlds"][0]))
            if p["version"]!=s["policy"]["version"]+1: raise ValueError("policy version")
            if {k:v for k,v in p.items() if k!="version"}!={k:v for k,v in s["policy"].items() if k!="version"}:
                s["fixed_history"]=False
            s["policy"]=p
        return self._admin(binding,opid,expected,body,update)

    def recover(self,binding,opid,expected,mode="KEEP",prefixes=None):
        """Privileged modeled recovery/fence. NEVER narrow surviving family.
        PREFIX/ENVELOPE are deliberate conservative loss of precision, with
        prefix verifiable from witness's old family; not arbitrary import of
        self-reported history or recovery of destroyed witness.
        """
        supplied={} if prefixes is None else {k:sorted(set(v)) for k,v in prefixes.items()}
        if mode not in ("KEEP","PREFIX","ENVELOPE") or (mode!="PREFIX" and supplied):
            raise ValueError("recovery mode")
        body={"kind":"recover","mode":mode,"prefixes":supplied}
        def update(s):
            model=s["model"]
            if not set(supplied)<=set(model["audiences"]): raise ValueError("unknown prefix scope")
            for scope,prior in model["audiences"].items():
                old=s["family"][scope]
                if old is None:
                    if supplied.get(scope): raise ValueError("unknown prior")
                    continue
                prev=set(map(frozenset,old))
                if mode=="KEEP": new=prev
                else:
                    prefix=frozenset(supplied.get(scope,[]))
                    if not all(prefix<=f for f in prev): raise ValueError("unverified prefix")
                    all_fields=set(model["worlds"][0])
                    if s["fixed_history"]:
                        gp=s["genesis_policy"]
                        # Only use a known historical fixed-policy bound.
                        pool={f for f in powerset(gp["allowed"]) if not f or safe(model,prior,f,gp)}
                    else:
                        # Old policy differed: cannot use today's feasibility
                        # to erase historical charges. All fields possible.
                        pool=powerset(all_fields)
                    new={f for f in pool if prefix<=f}
                if not prev or not prev<=new: raise ValueError("incomplete recovery family")
                s["family"][scope]=pack(new)
            s["generation"]+=1
            # Deliberately discard exact reservation metadata for earlier
            # generation in this compact recovery model, not the charges.
            # Older issued payloads may still arrive; charge family covers them.
            s["reservations"]={a:{} for a in model["audiences"]}
        return self._admin(binding,opid,expected,body,update)

    def admin_readback(self,binding,opid):
        try:
            with self._transaction(binding) as s:
                item=s["admin"].get(opid)
                return None if item is None else dict(item["outcome"])
        except ERRORS:
            return None

    def audit(self,binding,scope):
        with self._transaction(binding) as s:
            return {**self._position(s),"fixed_history":s["fixed_history"],"family":s["family"][scope],
                    "reservations":dict(s["reservations"][scope])}


class Replica:
    """Disposable primary/checkpoint: never used as permission evidence."""
    def __init__(self,path):
        self.path=Path(path).resolve()

    @classmethod
    def provision(cls,path,witness,binding,generation):
        r=cls(path)
        with witness._transaction(binding,generation) as s:
            _exclusive(r.path)
            with tx(r.path) as c:
                c.execute("CREATE TABLE checkpoint(id INTEGER PRIMARY KEY CHECK(id=1), epoch TEXT, genesis TEXT, generation INTEGER, seq INTEGER)")
                c.execute("INSERT INTO checkpoint VALUES(1,?,?,?,?)",(binding.epoch,binding.genesis,generation,s["seq"]))
        return r

    def sync(self,s):
        with tx(self.path) as c:
            row=c.execute("SELECT epoch,genesis,generation,seq FROM checkpoint WHERE id=1").fetchone()
            if (row is None or row[:3]!=(s["epoch"],s["genesis"],s["generation"])
                    or type(row[3]) is not int or not 0<=row[3]<=s["seq"]):
                raise ValueError("replica binding/generation/position")
            c.execute("UPDATE checkpoint SET seq=? WHERE id=1",(s["seq"],))


class Worker:
    """Pinned worker generation. Root commits before output. Replica sync
    failure after commit returns UNKNOWN, no refund. No automatic re-create."""
    def __init__(self,witness,binding,generation,primary,cache):
        self.witness=witness;self.binding=binding;self.generation=generation
        self.primary=Replica(primary);self.cache=Replica(cache)

    @classmethod
    def attach(cls,witness,binding,generation,primary,cache):
        w=cls(witness,binding,generation,primary,cache)
        with witness._transaction(binding,generation) as s:
            w.primary.sync(s)
        Replica.provision(cache,witness,binding,generation)
        return w

    def _sync(self,s):
        self.primary.sync(s);self.cache.sync(s)

    def prepare(self,token,rid,fields):
        try:
            with self.witness._transaction(self.binding,self.generation) as s:
                self._sync(s)
                out=self.witness._prepare(s,token,rid,fields)
            with self.witness._transaction(self.binding,self.generation) as s:
                self._sync(s)
            return out
        except ERRORS:
            return NO

    def release(self,token,rid,fields):
        return self.prepare(token,rid,fields).decision

    def accept(self,receipt):
        try:
            with self.witness._transaction(self.binding,self.generation) as s:
                self._sync(s)
                out=self.witness._accept(s,receipt)
            with self.witness._transaction(self.binding,self.generation) as s:
                self._sync(s)
            return out
        except ERRORS:
            return "UNKNOWN"
