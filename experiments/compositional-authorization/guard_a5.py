"""A5 offline epoch/checkpoint rotation over A4's actual SQLite quorum.

New roster is certified by an old quorum's terminal seal. Active replay is
bounded per epoch; complete application obligations and immutable seal proof
chain survive. Trusted one-time provisioning and fixed root pin remain external.
No automatic rebootstrap, actual network or production delivery fence.
"""
from dataclasses import dataclass
from pathlib import Path
import copy
import hmac
import json
import secrets

from guard_a1 import _json
from guard_a2 import Binding,NO,digest,wire,mac
from guard_a3 import ERRORS
from guard_a4 import Config,Coordinator,Node,LostReply,IDS,Q,MAX_SLOTS,_apply

META="_a5_epoch"
MAX_CAP=MAX_SLOTS


def _config(epoch,initial,keys,ticket,receipts):
    initial=_json(initial)
    gen=digest(wire((initial,[(a,digest(k)) for a,k in keys],digest(ticket),
                     [(a,digest(k)) for a,k in receipts],Q)))
    c=Config(Binding(epoch,gen),initial,keys,ticket,receipts)
    c.check()
    return c


def _roster(members):
    if (not isinstance(members,(list,tuple)) or len(members)!=4
            or any(not isinstance(m,str) or not m or len(m)>128 for m in members)
            or len(set(members))!=4):
        raise ValueError("four unique roster identities")
    return list(members)


def _meta(cfg):
    return json.loads(cfg.initial)[META]


def _root_check(root):
    root.check()
    m=_meta(root)
    if (m["number"]!=0 or m["offset"]!=0 or m["parent"] is not None
            or type(m["cap"]) is not int or not 1<=m["cap"]<=MAX_CAP
            or _roster(m["members"])!=m["members"]):
        raise ValueError("invalid root pin")


def genesis(*,cap=MAX_CAP,members=("A0","B0","C0","D0"),**kwargs):
    if type(cap) is not int or not 1<=cap<=MAX_CAP: raise ValueError("active slot cap")
    c=Config.make(**kwargs);s=json.loads(c.initial)
    s[META]={"number":0,"offset":0,"cap":cap,"parent":None,"members":_roster(members)}
    return Lineage(_config(c.binding.epoch,s,c.keys,c.ticket,c.receipts))


def _next_config(root,old,slot,snapshot,epoch,members):
    m=_meta(old)
    if (type(slot) is not int or not 1<=slot<=m["cap"]+1 or not isinstance(epoch,str)
            or len(epoch)!=64 or any(x not in "0123456789abcdef" for x in epoch)
            or epoch==old.binding.epoch or epoch==root.binding.epoch):
        raise ValueError("invalid epoch/slot")
    if snapshot.get(META)!=m: raise ValueError("snapshot metadata mismatch")
    new=copy.deepcopy(snapshot)
    new[META]={"number":m["number"]+1,"offset":m["offset"]+slot,
               "cap":m["cap"],"parent":[old.binding.epoch,old.binding.genesis,slot],
               "members":_roster(members)}
    # Synthetic key separation; secret root ticket never put in seal value.
    keys=tuple((a,bytes.fromhex(mac(root.ticket,"a5-voter-v1",_json(
        [epoch,new[META]["number"],a,new[META]["members"][i]])))) for i,a in enumerate(IDS))
    return _config(epoch,new,keys,root.ticket,root.receipts)


def _make_seal(root,old,slot,snapshot,epoch,members):
    n=_next_config(root,old,slot,snapshot,epoch,members)
    return {"kind":"seal","snapshot":copy.deepcopy(snapshot),"next_epoch":epoch,
            "members":_roster(members),"next_genesis":n.binding.genesis}


def _verify_seal(root,old,cert,actual=None):
    slot=cert["slot"]
    if not old.valid(cert,slot): raise ValueError("bad seal certificate")
    cmd=json.loads(cert["value"])
    if cmd.get("kind")!="seal": raise ValueError("not a seal")
    if actual is not None and cmd["snapshot"]!=actual:
        raise ValueError("seal snapshot differs from certified replay")
    new=_next_config(root,old,slot,cmd["snapshot"],cmd["next_epoch"],cmd["members"])
    if new.binding.genesis!=cmd["next_genesis"]: raise ValueError("bad checkpoint commitment")
    return new


@dataclass(frozen=True)
class Lineage:
    """Immutable pin + append-only canonical seal certificates, not a head lease."""
    root: Config
    proofs: tuple[str,...]=()

    def current(self):
        _root_check(self.root);c=self.root;seen={c.binding.epoch}
        for p in self.proofs:
            if not isinstance(p,str) or _json(json.loads(p))!=p: raise ValueError("noncanonical proof")
            c=_verify_seal(self.root,c,json.loads(p))
            if c.binding.epoch in seen: raise ValueError("repeated epoch nonce")
            seen.add(c.binding.epoch)
        return c

    def advance(self,cert):
        # Revalidate complete immutable chain; a historical proof is not a freshness lease.
        n=Lineage(self.root,self.proofs+(_json(cert),))
        n.current()
        return n

    def receiver(self,scope):
        # Application receipt/envelope namespace stays stable across consensus epochs.
        return self.root.receiver(scope)


def _directory(base,cfg):
    return Path(base).resolve()/cfg.binding.epoch


def provision_epoch(base,lineage):
    """Trusted operator one-time exclusive initialization *after* authorized seal.

    Never call to repair a lost epoch. If directory exists, fail rather than
    recreating missing members. Partial initialization is an explicit HOLD.
    Complete loss/replacement of the root location is outside the fault model.
    """
    cfg=lineage.current();p=_directory(base,cfg)
    p.mkdir(mode=0o700,parents=False,exist_ok=False)
    return tuple(Node.create(p/(a+".db"),a,cfg) for a in IDS)


def open_epoch(base,lineage,after_votes=None):
    cfg=lineage.current();p=_directory(base,cfg)
    # Node opens rw only; missing directory/files do not get created here.
    nodes=tuple(Node(p/(a+".db"),a,cfg) for a in IDS)
    return EpochCoordinator(lineage,nodes,after_votes)


class EpochCoordinator(Coordinator):
    """No mutable centralized epoch pointer; sealed old coordinator self-fences.

    Every normal operation needs a newly chosen slot, including reads/retries.
    At cap, reserve one extra slot for a terminal checkpoint. Rotation is an
    explicit trusted operation. A seal can never authorize a recipient release.
    """
    def __init__(self,lineage,nodes,after_votes=None):
        self.lineage=lineage
        super().__init__(lineage.current(),nodes,after_votes)
        self.meta=_meta(self.cfg)
        self.cap=self.meta["cap"]

    def _submit(self,cmd,default):
        try:
            own=_json(cmd)
            with self._lock:
                s=json.loads(self.cfg.initial)
                for slot in range(1,self.cap+1):
                    cert=self._known(slot);mine=False
                    if cert is None: cert,mine=self._choose(slot,own)
                    event=json.loads(cert["value"])
                    if event.get("kind")=="seal":
                        _verify_seal(self.lineage.root,self.cfg,cert,s)
                        return default
                    result=_apply(self.lineage.root,s,self.meta["offset"]+slot,event)
                    if mine: return result
            return default
        except ERRORS+(LostReply,):
            return default

    def rotate(self,members=None):
        """Return historical terminal certificate (dict) or None; not an ALLOW.

        Fresh proposal recomputes snapshot at each candidate slot after replay.
        Reconcile already-accepted seal even if caller suggests another roster.
        The final reserved slot is never used for ordinary operations.
        """
        try:
            roster=_roster(self.meta["members"] if members is None else members)
            epoch=secrets.token_hex(32)
            with self._lock:
                s=json.loads(self.cfg.initial)
                for slot in range(1,self.cap+2):
                    cert=self._known(slot)
                    if cert is None:
                        own=_json(_make_seal(self.lineage.root,self.cfg,slot,s,epoch,roster))
                        cert,_=self._choose(slot,own)
                    event=json.loads(cert["value"])
                    if event.get("kind")=="seal":
                        _verify_seal(self.lineage.root,self.cfg,cert,s)
                        return cert
                    if slot>self.cap: raise ValueError("ordinary event in reserved slot")
                    _apply(self.lineage.root,s,self.meta["offset"]+slot,event)
            return None
        except ERRORS+(LostReply,):
            return None

    def continuation(self,cert):
        return self.lineage.advance(cert)
