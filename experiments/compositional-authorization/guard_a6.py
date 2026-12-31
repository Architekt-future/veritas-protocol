"""A6: verified warm prefix, not a local authority or freshness lease.

A5 protocol, state and quorum unchanged. Cache is immutable process-local
projection derived only from certified contiguous prefix. Every fresh result
still chooses a fresh slot. No imported/durable cache, no orphaned proof trust.
"""
from dataclasses import dataclass
import json
import secrets

from guard_a1 import _json
from guard_a3 import ERRORS
from guard_a4 import Coordinator,Node,LostReply,IDS,Config,_apply
from guard_a5 import Lineage,EpochCoordinator,_meta,_root_check,_verify_seal,_make_seal,_roster,_directory


@dataclass(frozen=True,init=False)
class VerifiedLineage:
    """Trusted in-process validation result. Not a current-head certificate.

    Construct from full root+proofs, or incrementally via valid next seal.
    This type is never deserialized/imported as a trusted validation result.
    Fresh process must validate full lineage; no proof or obligation is erased.
    """
    lineage: Lineage
    cfg: Config
    epochs: frozenset

    def __init__(self,lineage):
        if not isinstance(lineage,Lineage): raise TypeError("expected full lineage")
        lineage=Lineage(lineage.root,tuple(lineage.proofs))
        _root_check(lineage.root)
        c=lineage.root;seen={c.binding.epoch}
        for p in lineage.proofs:
            if not isinstance(p,str) or _json(json.loads(p))!=p: raise ValueError("noncanonical proof")
            c=_verify_seal(lineage.root,c,json.loads(p))
            if c.binding.epoch in seen: raise ValueError("repeated epoch nonce")
            seen.add(c.binding.epoch)
        object.__setattr__(self,"lineage",lineage)
        object.__setattr__(self,"cfg",c)
        object.__setattr__(self,"epochs",frozenset(seen))

    def advance(self,cert):
        # Validate ONLY the new seal against the already verified prior config.
        # Prior proof values are immutable canonical strings.
        p=_json(cert)
        c=_verify_seal(self.lineage.root,self.cfg,json.loads(p))
        if c.binding.epoch in self.epochs: raise ValueError("repeated epoch nonce")
        n=object.__new__(VerifiedLineage)
        object.__setattr__(n,"lineage",Lineage(self.lineage.root,self.lineage.proofs+(p,)))
        object.__setattr__(n,"cfg",c)
        object.__setattr__(n,"epochs",self.epochs|{c.binding.epoch})
        return n

    def current(self):
        return self.cfg

    def receiver(self,scope):
        return self.lineage.receiver(scope)


def verified(lineage):
    return lineage if type(lineage) is VerifiedLineage else VerifiedLineage(lineage)


def provision_cached(base,lineage):
    """Same exclusive location / once-only provisioning assumptions as A5."""
    v=verified(lineage);cfg=v.current();p=_directory(base,cfg)
    p.mkdir(mode=0o700,parents=False,exist_ok=False)
    return tuple(Node.create(p/(a+".db"),a,cfg) for a in IDS)


def open_cached(base,lineage,after_votes=None):
    v=verified(lineage);cfg=v.current();p=_directory(base,cfg)
    return CachedCoordinator(v,tuple(Node(p/(a+".db"),a,cfg) for a in IDS),after_votes)


@dataclass(frozen=True)
class _Prefix:
    slot: int
    state: str
    seal: str | None = None


class CachedCoordinator(EpochCoordinator):
    """Trusted private volatile cache; no exported/imported cache token.

    Old certificates establish an immutable prefix under the fixed-one
    rollback contract, not the current head. Warm calls inspect/reconcile the
    next slot, choosing a new one before returning. Crash/discard => cold replay.
    """
    def __init__(self,lineage,nodes,after_votes=None):
        self.verified_lineage=verified(lineage)
        self.lineage=self.verified_lineage.lineage
        # Avoid A5's second complete chain validation at construction.
        Coordinator.__init__(self,self.verified_lineage.current(),nodes,after_votes)
        self.meta=_meta(self.cfg);self.cap=self.meta["cap"]
        self._prefix=_Prefix(0,self.cfg.initial)
        self._busy=False

    def discard(self):
        """Trusted operator fault injection: lose all volatile prefix state.
        Keep proposer incarnation/counter; no imported prefix or stale snapshot.
        """
        with self._lock:
            if self._busy: raise ValueError("cannot discard during operation")
            self._prefix=_Prefix(0,self.cfg.initial)

    def _submit(self,cmd,default):
        return self._run(cmd,default,None)

    def rotate(self,members=None):
        try:
            roster=_roster(self.meta["members"] if members is None else members)
            return self._run(None,None,(secrets.token_hex(32),roster))
        except ERRORS:
            return None

    def continuation(self,cert):
        return self.verified_lineage.advance(cert)

    def _run(self,cmd,default,rotation):
        try:
            own=None if rotation else _json(cmd)
            with self._lock:
                # A same-instance callback must not reenter and regress frontier.
                if self._busy: return default
                self._busy=True
                try:
                    p=self._prefix
                    if p.seal is not None:
                        return json.loads(p.seal) if rotation else default
                    s=json.loads(p.state)
                    for slot in range(p.slot+1,self.cap+(2 if rotation else 1)):
                        cert=self._known(slot);mine=False
                        if cert is None:
                            value=own
                            if rotation:
                                value=_json(_make_seal(self.lineage.root,self.cfg,slot,s,*rotation))
                            cert,mine=self._choose(slot,value)
                        if not self.cfg.valid(cert,slot): raise ValueError("invalid prefix certificate")
                        event=json.loads(cert["value"])
                        if event.get("kind")=="seal":
                            _verify_seal(self.lineage.root,self.cfg,cert,s)
                            self._prefix=_Prefix(slot,_json(s),_json(cert))
                            return json.loads(self._prefix.seal) if rotation else default
                        if slot>self.cap: raise ValueError("ordinary event in reserved slot")
                        result=_apply(self.lineage.root,s,self.meta["offset"]+slot,event)
                        # Canonical immutable state prevents callers from mutating
                        # cached state via returned audit/receipt/admin objects.
                        # If application/serialization fails, last prefix is intact.
                        self._prefix=_Prefix(slot,_json(s))
                        if mine and not rotation and cert["value"]==own: return result
                    return default
                finally:
                    self._busy=False
        except ERRORS+(LostReply,):
            return default
