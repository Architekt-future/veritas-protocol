"""A6 authored finite oracle with stale warm coordinator and fresh competitors.

Only synthetic actual SQLite. Same A5 finite model; independently compare
possible-world partitions, not the guard decision helper. Cache loss, one fixed
rollback, changed quorum, unpublished predecessor, stale generation and seal.
"""
from collections import Counter
from itertools import product,combinations
from tempfile import TemporaryDirectory
import json

from fixture import FIELDS,WORLDS
from test_guard_a6 import setup,rotate,T1,T2,T3
from guard_a6 import open_cached
from guard_a5 import open_epoch
from guard_a4 import LostReply
from guard import Status

MODELS=(WORLDS,tuple(w for i,w in enumerate(WORLDS) if i!=3))
HISTORIES=(("row",),("column",),("common",),("row","common"))
MODES=("KEEP","PREFIX","ENVELOPE")
FAULTS=("stale","discard","rollback_quorum","lost_reply_rollback")

def safe(ws,fields):
    return all(len({w["identifier"] for w in ws if all(w[f]==x[f] for f in fields)})>=2 for x in ws)

def oracle(ws,family,fields):
    x={safe(ws,f|set(fields)) for f in family}
    return "ALLOW" if x=={True} else "BLOCK" if x=={False} else "UNKNOWN"

def check(g,scope,fam,gen,counts):
    state=g.audit(scope)
    assert state is not None and state["generation"]==gen
    assert {frozenset(f) for f in state["family"]}==fam
    counts["scope_readbacks"]+=1

def decide(g,ws,actual,fam,fields,rid,counts,vector):
    expected=oracle(ws,fam,fields)
    p=g.release(T2,rid,fields);assert p.status.name==expected
    counts["decisions"]+=1;counts[expected]+=1;vector.append(expected)
    counts["family_world_checks"]+=len(fam)*len(ws)
    if expected=="ALLOW":
        assert dict(p.payload)=={f:ws[actual][f] for f in fields}
        return {f|set(fields) for f in fam}
    assert not p.payload
    return fam

def trace(ws,actual,history,mode,fault,counts):
    vector=[]
    with TemporaryDirectory() as dp:
        v,g=setup(dp,cap=20,actual=actual,worlds=ws)
        old=g.nodes[0].path.read_bytes()
        fam={frozenset()}
        check(g,"reader",fam,1,counts);assert g._prefix.slot==1
        # The warm coordinator has seen only slot one. Competitor may be A5
        # cold replay or A6 warm; both implement the same on-disk protocol.
        writer=open_epoch(dp,v.lineage) if fault=="stale" else open_cached(dp,v)
        if fault in ("rollback_quorum","lost_reply_rollback"):
            writer.nodes[3].online=False
        for i,field in enumerate(history):
            expected=oracle(ws,fam,(field,))
            if i==0 and fault=="lost_reply_rollback":
                def fail(_):raise LostReply("durable, unpublished")
                writer.after_votes=fail
                p=writer.release(T1,f"g1:h{i}",(field,));assert p.status is Status.UNKNOWN
                writer.after_votes=None;counts["lost_replies"]+=1
            else:
                p=writer.release(T1,f"g1:h{i}",(field,));assert p.status.name==expected
            counts["history_operations"]+=1;vector.append(p.status.name)
            if expected=="ALLOW":fam={f|{field} for f in fam}
        prefix=set.intersection(*(set(f) for f in fam)) if mode=="PREFIX" else set()
        prefixes={"reader":sorted(prefix)} if mode=="PREFIX" else None
        r=writer.recover("target",{"reader":1},{"reader":mode},prefixes)
        assert r is not None;counts["targeted_recoveries"]+=1
        if mode!="KEEP":
            pool={frozenset(c) for n in range(len(FIELDS)+1) for c in combinations(FIELDS,n)
                  if not c or safe(ws,c)}
            fam={f for f in pool if prefix<=f}
        assert g._prefix.slot==1
        if fault in ("rollback_quorum","lost_reply_rollback"):
            g.nodes[0].path.write_bytes(old);g.nodes[2].online=False
            counts["fixed_rollbacks"]+=1
        if fault=="discard":
            g.discard();assert g._prefix.slot==0;counts["discards"]+=1
        assert g.release(T1,"g1:stale",("common",)).status is Status.UNKNOWN
        counts["old_scope_generation_fences"]+=1
        check(g,"reader",fam,2,counts);check(g,"other",{frozenset()},1,counts)
        counts["catchups"]+=1
        other=g.prepare(T3,"g1:other",("common",));assert other.decision.status is Status.ALLOW
        counts["untouched_scope_allows"]+=1
        before=g._prefix.slot
        was=[n.online for n in g.nodes]
        g.nodes[1].online=g.nodes[2].online=g.nodes[3].online=False
        assert g.prepare(T3,"g1:other",("common",)).decision.status is Status.UNKNOWN
        assert g.audit("other") is None
        assert g._prefix.slot==before
        counts["no_quorum_replay_holds"]+=1;counts["no_quorum_read_holds"]+=1
        for n,b in zip(g.nodes,was):n.online=b
        assert g.prepare(T3,"g1:other",("common",))==other
        counts["exact_replays_after_quorum"]+=1
        for i,fields in enumerate((("column",),("row",))):
            fam=decide(g,ws,actual,fam,fields,f"g2:x{i}",counts,vector)
            check(g,"reader",fam,2,counts)
        # Another coordinator seals; original warm instance is stale again.
        z=open_cached(dp,v)
        if fault in ("rollback_quorum","lost_reply_rollback"):z.nodes[2].online=False
        n,h,c=rotate(dp,z,("A1","B0","C0","D0"))
        counts["seals"]+=1
        assert g.release(T1,"g2:stale-epoch",("common",)).status is Status.UNKNOWN
        counts["old_epoch_fences"]+=1
        check(h,"reader",fam,2,counts);check(h,"other",{frozenset({"common"})},1,counts)
        for i,fields in enumerate((("common",),("identifier",))):
            fam=decide(h,ws,actual,fam,fields,f"g2:y{i}",counts,vector)
            check(h,"reader",fam,2,counts)
        assert h.prepare(T3,"g1:other",("common",))==other
        counts["cross_epoch_exact_replays"]+=1
        # Volatile verified prefix lost; exact replay still correct, no new authority.
        h.discard()
        check(h,"reader",fam,2,counts)
        counts["post_rotation_discards"]+=1
    return vector

def run():
    counts=Counter();vectors={}
    for mi,ws in enumerate(MODELS):
        for history,mode,fault in product(HISTORIES,MODES,FAULTS):
            key=(mi,history,mode,fault)
            for actual in range(len(ws)):
                v=trace(ws,actual,history,mode,fault,counts)
                if key in vectors:
                    assert v==vectors[key];counts["matched_actual_world_vectors"]+=1
                else:vectors[key]=v
                counts["traces"]+=1
    counts["baseline_vectors"]=len(vectors)
    return dict(sorted(counts.items()))
if __name__=="__main__":
    print(json.dumps(run(),sort_keys=True,indent=2))
