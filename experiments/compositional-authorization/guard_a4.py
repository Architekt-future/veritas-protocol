"""Offline distributed epistemic support: four local durable acceptors, Q=3.

Fixed at most ONE identity may lose persistence, honest non-equivocating
coordinators, pinned genesis/keys. Not a real network or production consensus.
Historical certificates are NOT freshness leases: every result needs a fresh
chosen log operation. No automatic rebootstrap, refund, or degraded quorum.
"""
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path
import copy
import hmac
import json
import secrets
from threading import RLock

from guard import Decision, Status
from guard_a1 import _build_model, _policy_dict, _project, _json, _name, _token_digest, _ID
from guard_a2 import Binding, Envelope, Receipt, Receiver, Prepared, NO, digest, wire, mac
from guard_a3 import tx, _exclusive, decide, safe, pack, powerset, epoch_id, ERRORS, MAX_FIELDS

IDS=("A","B","C","D")
Q=3
MAX_SLOTS=4096


@dataclass(frozen=True)
class Config:
    binding: Binding
    initial: str
    keys: tuple
    ticket: bytes
    receipts: tuple

    @classmethod
    def make(cls, *, worlds, actual_index, audiences, credentials, policy, derived=()):
        model=_build_model(worlds,actual_index,tuple(derived),audiences,credentials)
        if len(model["worlds"][0])>MAX_FIELDS: raise ValueError("finite model limit")
        p=_policy_dict(policy,set(model["worlds"][0]))
        if p["version"]!=1: raise ValueError("bootstrap version")
        initial=_json({"model":model,"genesis_policy":p,"policy":p,"fixed_history":True,
                       "gens":{a:1 for a in model["audiences"]},
                       "family":{a:None if prior is None else [[]] for a,prior in model["audiences"].items()},
                       "reservations":{a:{} for a in model["audiences"]},"admin":{}})
        keys=tuple((a,secrets.token_bytes(32)) for a in IDS)
        ticket=secrets.token_bytes(32)
        receipts=tuple((a,secrets.token_bytes(32)) for a in model["audiences"])
        # Pin the complete immutable bootstrap, including key fingerprints.
        gen=digest(wire((initial,[(a,digest(k)) for a,k in keys],digest(ticket),
                         [(a,digest(k)) for a,k in receipts],Q)))
        return cls(Binding(secrets.token_hex(32),gen),initial,keys,ticket,receipts)

    def check(self):
        gen=digest(wire((self.initial,[(a,digest(k)) for a,k in self.keys],digest(self.ticket),
                         [(a,digest(k)) for a,k in self.receipts],Q)))
        if tuple(a for a,_ in self.keys)!=IDS or gen!=self.binding.genesis:
            raise ValueError("bootstrap digest mismatch")

    def receiver(self,scope):
        return Receiver(scope,self.binding,self.ticket,dict(self.receipts)[scope])

    def sign(self,node,slot,ballot,value):
        body=_json([self.binding.epoch,self.binding.genesis,slot,ballot,digest(value.encode("ascii"))])
        return mac(dict(self.keys)[node],"a4-accept-v1",body)

    def valid(self,cert,slot):
        try:
            if cert["slot"]!=slot or type(slot) is not int or slot<=0: return False
            ballot=cert["ballot"]; value=cert["value"]
            if not ballot_ok(ballot) or not isinstance(value,str) or _json(json.loads(value))!=value: return False
            votes=cert["votes"]
            return (isinstance(votes,dict) and Q<=len(votes)<=len(IDS)
                    and all(a in IDS and hmac.compare_digest(sig,self.sign(a,slot,ballot,value))
                            for a,sig in votes.items()))
        except ERRORS:
            return False


def ballot_ok(b):
    return (isinstance(b,(tuple,list)) and len(b)==2 and type(b[0]) is int and b[0]>0
            and isinstance(b[1],str) and len(b[1])==32)


class Node:
    """Trusted local acceptor. Explicit create only; missing file never re-created."""
    def __init__(self,path,identity,cfg):
        cfg.check()
        if identity not in IDS: raise ValueError("identity")
        self.path=Path(path).resolve(); self.identity=identity; self.cfg=cfg
        self.online=True

    @classmethod
    def create(cls,path,identity,cfg):
        n=cls(path,identity,cfg);_exclusive(n.path)
        with tx(n.path) as c:
            c.execute("CREATE TABLE meta (body TEXT NOT NULL)")
            c.execute("INSERT INTO meta VALUES(?)",(n.meta,))
            c.execute("CREATE TABLE slots (slot INTEGER PRIMARY KEY, promise TEXT, accepted TEXT, value TEXT, cert TEXT)")
        return n

    @property
    def meta(self):
        return _json([self.identity,self.cfg.binding.epoch,self.cfg.binding.genesis])

    @contextmanager
    def _tx(self):
        if not self.online: raise OSError("offline")
        with tx(self.path) as c:
            if c.execute("SELECT body FROM meta").fetchall()!=[(self.meta,)]:
                raise ValueError("replica identity/bootstrap mismatch")
            yield c

    @staticmethod
    def _row(c,slot):
        row=c.execute("SELECT promise,accepted,value,cert FROM slots WHERE slot=?",(slot,)).fetchone()
        if row is None:
            c.execute("INSERT INTO slots(slot) VALUES(?)",(slot,))
            return None,None,None,None
        p,a,v,x=row
        return (None if p is None else tuple(json.loads(p)),
                None if a is None else tuple(json.loads(a)),v,None if x is None else json.loads(x))

    def prepare(self,slot,b):
        if type(slot) is not int or slot<=0 or not ballot_ok(b): raise ValueError("slot/ballot")
        b=tuple(b)
        with self._tx() as c:
            p,a,v,_=self._row(c,slot)
            if p is not None and b<p: return False,p,None,None
            c.execute("UPDATE slots SET promise=? WHERE slot=?",(_json(b),slot))
            return True,b,a,v

    def accept(self,slot,b,v):
        if type(slot) is not int or slot<=0 or not ballot_ok(b) or _json(json.loads(v))!=v: raise ValueError("command")
        b=tuple(b)
        with self._tx() as c:
            p,a,old,cert=self._row(c,slot)
            if (p is not None and b<p) or (a==b and old!=v) or (cert is not None and cert["value"]!=v):
                return None
            c.execute("UPDATE slots SET promise=?,accepted=?,value=? WHERE slot=?",(_json(b),_json(b),v,slot))
        # Never sign before the SQLite commit.
        return self.cfg.sign(self.identity,slot,b,v)

    def readcert(self,slot):
        with self._tx() as c:
            row=c.execute("SELECT cert FROM slots WHERE slot=?",(slot,)).fetchone()
            return None if row is None or row[0] is None else json.loads(row[0])

    def learn(self,cert):
        slot=cert["slot"]
        if not self.cfg.valid(cert,slot): raise ValueError("invalid certificate")
        with self._tx() as c:
            _,_,_,old=self._row(c,slot)
            if old is not None and old["value"]!=cert["value"]: raise ValueError("conflicting learned certificates")
            c.execute("UPDATE slots SET cert=? WHERE slot=?",(_json(cert),slot))


class LostReply(Exception):
    """Fault injection only, after durable accepts and before learning/reply."""


def _envelope(cfg,s,scope,rid,event):
    fields=event["fields"]
    payload=tuple(zip(fields,_project(s["model"]["worlds"],s["model"]["actual"],fields)))
    body=_json({"epoch":cfg.binding.epoch,"genesis":cfg.binding.genesis,"generation":s["gens"][scope],
                "scope":scope,"request_id":rid,"seq":event["seq"],"version":event["version"],
                "fields":fields,"payload_sha256":digest(wire(payload))})
    return Envelope(body,payload,mac(cfg.ticket,"ticket-v1",body))


def _position(s):
    return {"generations":dict(s["gens"]),"version":s["policy"]["version"]}


def _apply(cfg,s,slot,cmd):
    """Replay deterministic committed commands. Invalid commands do not change state."""
    k=cmd["kind"]
    if k=="reserve":
        rid,fields=cmd["rid"],cmd["fields"]
        scope=s["model"]["credentials"].get(cmd["credential"])
        if (scope is None or not epoch_id(s["gens"][scope],rid) or not isinstance(fields,list)
                or not fields or any(not _name(f) for f in fields) or len(set(fields))!=len(fields)
                or not set(fields)<=set(s["model"]["worlds"][0])): return NO
        prior=s["model"]["audiences"][scope]; fam=s["family"][scope]
        if prior is None or fam is None: return NO
        old=s["reservations"][scope].get(rid)
        if old is not None:
            if old["version"]!=s["policy"]["version"] or old["fields"]!=fields: return NO
            env=_envelope(cfg,s,scope,rid,old)
            return Prepared(Decision(Status.ALLOW,env.payload),env)
        status=decide(s["model"],prior,fam,fields,s["policy"])
        if status is not Status.ALLOW: return Prepared(Decision(status))
        s["family"][scope]=pack(set(f)|set(fields) for f in fam)
        event={"fields":fields,"version":s["policy"]["version"],"seq":slot,"confirmed":False}
        s["reservations"][scope][rid]=event
        env=_envelope(cfg,s,scope,rid,event)
        return Prepared(Decision(Status.ALLOW,env.payload),env)
    if k=="receipt":
        try:
            b=json.loads(cmd["body"]); scope=b["scope"]; rid=b["request_id"]
            if b["generation"]!=s["gens"].get(scope): return "UNKNOWN"
            e=s["reservations"].get(scope,{}).get(rid)
            if e is None: return "UNKNOWN"
            env=_envelope(cfg,s,scope,rid,e)
            if env.body!=cmd["body"] or not hmac.compare_digest(mac(dict(cfg.receipts)[scope],"complete-v1",env.body),cmd["signature"]):
                return "REJECTED"
            e["confirmed"]=True
            return "CONFIRMED"
        except ERRORS: return "REJECTED"
    if k=="receipt_status":
        scope=cmd["scope"]
        if cmd["generation"]!=s["gens"].get(scope): return "UNKNOWN"
        e=s["reservations"].get(scope,{}).get(cmd["rid"])
        return "UNKNOWN" if e is None else ("CONFIRMED" if e["confirmed"] else "RESERVED")
    if k=="audit":
        scope=cmd["scope"]
        if scope not in s["gens"]: return None
        return {**_position(s),"generation":s["gens"][scope],"fixed_history":s["fixed_history"],
                "family":copy.deepcopy(s["family"][scope]),"reservations":copy.deepcopy(s["reservations"][scope])}
    if k=="admin_readback":
        old=s["admin"].get(cmd["opid"])
        return None if old is None else copy.deepcopy(old["outcome"])
    if k not in ("recover","policy"): return None
    opid=cmd["opid"]
    if not isinstance(opid,str) or not _ID.fullmatch(opid): return None
    old=s["admin"].get(opid)
    if old is not None:
        return copy.deepcopy(old["outcome"]) if old["request"]==cmd else None
    t=copy.deepcopy(s)
    try:
        if k=="policy":
            p=cmd["policy"]
            if type(cmd["expected"]) is not int or cmd["expected"]!=t["policy"]["version"] or p["version"]!=t["policy"]["version"]+1: return None
            if {k:v for k,v in p.items() if k!="version"}!={k:v for k,v in t["policy"].items() if k!="version"}:
                t["fixed_history"]=False
            t["policy"]=p
        else:
            modes,expected,prefixes=cmd["modes"],cmd["expected"],cmd["prefixes"]
            if not modes or set(modes)!=set(expected) or not set(prefixes)<=set(modes): return None
            for scope,mode in modes.items():
                if (scope not in t["gens"] or type(expected[scope]) is not int or expected[scope]!=t["gens"][scope]
                    or mode not in ("KEEP","PREFIX","ENVELOPE") or (scope in prefixes and mode!="PREFIX")): return None
                prev=t["family"][scope]; prior=t["model"]["audiences"][scope]
                prefix=frozenset(prefixes.get(scope,[]))
                if prev is None:
                    if prefix: return None
                elif mode!="KEEP":
                    oldfam=set(map(frozenset,prev))
                    if not all(prefix<=f for f in oldfam): return None
                    if t["fixed_history"]:
                        gp=t["genesis_policy"]
                        pool={f for f in powerset(gp["allowed"]) if not f or safe(t["model"],prior,f,gp)}
                    else: pool=powerset(t["model"]["worlds"][0])
                    new={f for f in pool if prefix<=f}
                    if not oldfam or not oldfam<=new: return None
                    t["family"][scope]=pack(new)
                t["gens"][scope]+=1
                t["reservations"][scope]={}
        outcome=_position(t)
        t["admin"][opid]={"request":cmd,"outcome":outcome}
        s.clear();s.update(t)
        return copy.deepcopy(outcome)
    except ERRORS: return None


class Coordinator:
    """Stateless-replay coordinator; fresh incarnation and per-incarnation lock."""
    def __init__(self,cfg,nodes,after_votes=None):
        cfg.check()
        self.cfg=cfg;self.nodes=tuple(nodes);self.after_votes=after_votes
        if (len(self.nodes)!=len(IDS) or {n.identity for n in self.nodes}!=set(IDS)
                or any(n.cfg!=cfg for n in self.nodes)
                or len({n.path for n in self.nodes})!=len(IDS)): raise ValueError("pinned distinct membership")
        self._id=secrets.token_hex(16);self._round=0;self._lock=RLock()

    def _known(self,slot):
        certs=[]
        for n in self.nodes:
            try: cert=n.readcert(slot)
            except ERRORS: continue
            if cert is not None:
                if not self.cfg.valid(cert,slot): raise ValueError("invalid certificate")
                certs.append(cert)
        if len({c["value"] for c in certs})>1: raise ValueError("two conflicting certificates")
        return certs[0] if certs else None

    def _choose(self,slot,own):
        for _ in range(8):
            self._round+=1;b=(self._round,self._id)
            promised=[]
            for n in self.nodes:
                try:
                    yes,p,a,v=n.prepare(slot,b)
                    self._round=max(self._round,p[0])
                    if yes: promised.append((n,a,v))
                except ERRORS: continue
            if len(promised)<Q: continue
            accepted=[(a,v) for _,a,v in promised if a is not None]
            if accepted:
                highest=max(a for a,_ in accepted); values={v for a,v in accepted if a==highest}
                if len(values)!=1: raise ValueError("equivocation")
                v=values.pop()
            else: v=own
            votes={}
            for n,_,_ in promised:
                try:
                    sig=n.accept(slot,b,v)
                    if sig is not None: votes[n.identity]=sig
                except ERRORS: continue
            if len(votes)<Q: continue
            cert={"slot":slot,"ballot":list(b),"value":v,"votes":votes}
            if not self.cfg.valid(cert,slot): raise ValueError("invalid newly chosen certificate")
            if self.after_votes is not None: self.after_votes(cert)
            for n in self.nodes:
                try: n.learn(cert)
                except ERRORS: continue
            # Reconcile a previously accepted value, even if it equals our own.
            return cert,not accepted
        raise LostReply("no fresh quorum")

    def _submit(self,cmd,default):
        try:
            own=_json(cmd)
            with self._lock:
                s=json.loads(self.cfg.initial)
                for slot in range(1,MAX_SLOTS+1):
                    cert=self._known(slot);mine=False
                    if cert is None: cert,mine=self._choose(slot,own)
                    result=_apply(self.cfg,s,slot,json.loads(cert["value"]))
                    if mine: return result
            return default
        except ERRORS+(LostReply,):
            return default

    def prepare(self,token,rid,fields):
        try:
            d=_token_digest(token)
            if d is None or not isinstance(fields,(tuple,list)): return NO
            return self._submit({"kind":"reserve","credential":d,"rid":rid,"fields":list(fields)},NO)
        except ERRORS: return NO

    def release(self,token,rid,fields):
        return self.prepare(token,rid,fields).decision

    def recover(self,opid,expected,modes,prefixes=None):
        return self._submit({"kind":"recover","opid":opid,"expected":expected,"modes":modes,
                             "prefixes":{} if prefixes is None else prefixes},None)

    def policy(self,opid,expected,policy):
        try:
            p=_policy_dict(policy,set(json.loads(self.cfg.initial)["model"]["worlds"][0]))
            return self._submit({"kind":"policy","opid":opid,"expected":expected,"policy":p},None)
        except ERRORS: return None

    def accept(self,receipt):
        if not isinstance(receipt,Receipt): return "REJECTED"
        return self._submit({"kind":"receipt","body":receipt.body,"signature":receipt.signature},"UNKNOWN")

    def receipt_status(self,generation,scope,rid):
        if type(generation) is not int or not isinstance(scope,str) or not isinstance(rid,str): return "UNKNOWN"
        return self._submit({"kind":"receipt_status","generation":generation,"scope":scope,"rid":rid},"UNKNOWN")

    def audit(self,scope):
        if not isinstance(scope,str): return None
        return self._submit({"kind":"audit","scope":scope},None)

    def admin_readback(self,opid):
        if not isinstance(opid,str): return None
        return self._submit({"kind":"admin_readback","opid":opid},None)


def provision(directory,**kwargs):
    cfg=Config.make(**kwargs);p=Path(directory)
    return cfg,tuple(Node.create(p/(a+".db"),a,cfg) for a in IDS)
