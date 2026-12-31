"""Finite A4 authored matrix. Independent set-partition oracle, no guard decision helper."""
from collections import Counter
from itertools import combinations,product
from tempfile import TemporaryDirectory
import hashlib,json

from fixture import FIELDS,WORLDS
from guard import Status
from guard_a4 import Coordinator,LostReply
from test_guard_a4 import setup,T1,T2,T3

MODELS=(WORLDS,tuple(w for i,w in enumerate(WORLDS) if i!=3))
HISTORIES=(("row",),("column",),("common",),("row","common"))
MODES=("KEEP","PREFIX","ENVELOPE")
FAULTS=("one_offline","one_rollback_changed_quorum","lost_reply_one_rollback","two_offline_then_recover")
SEQUENCE=(("column",),("row",),("common",),("identifier",))

def subsets(fields):
    return {frozenset(c) for n in range(len(fields)+1) for c in combinations(fields,n)}

def world_safe(ws,fields):
    # For every possible world, no selected projection uniquely identifies it.
    return all(len({w["identifier"] for w in ws if all(w[f]==x[f] for f in fields)})>=2 for x in ws)

def oracle(ws,family,fields):
    outcomes={world_safe(ws,h|set(fields)) for h in family}
    return "ALLOW" if outcomes=={True} else "BLOCK" if outcomes=={False} else "UNKNOWN"

def check_family(g,scope,family,gen,counts):
    state=g.audit(scope);assert state is not None and state["generation"]==gen
    assert {frozenset(x) for x in state["family"]}==family
    counts["scope_readbacks"]+=1

def trace(ws,actual,history,mode,fault,counts):
    vector=[]
    with TemporaryDirectory() as dp:
        cfg,nodes=setup(dp,actual,ws)
        a,b,c,d=nodes;old_a=a.path.read_bytes()
        d.online=False;g=Coordinator(cfg,nodes);fam={frozenset()}
        for i,field in enumerate(history):
            expected=oracle(ws,fam,(field,))
            if i==0 and fault=="lost_reply_one_rollback":
                def fail(_): raise LostReply("chosen but no reply")
                p=Coordinator(cfg,nodes,fail).release(T1,f"g1:h{i}",(field,))
                assert p.status is Status.UNKNOWN
                g=Coordinator(cfg,nodes)
            else:
                p=g.release(T1,f"g1:h{i}",(field,))
                assert p.status.name==expected
            counts["history_operations"]+=1;vector.append(p.status.name)
            if expected=="ALLOW": fam={h|{field} for h in fam}
        if fault in ("one_rollback_changed_quorum","lost_reply_one_rollback"):
            a.path.write_bytes(old_a);d.online=True;c.online=False;g=Coordinator(cfg,nodes)
        if fault=="two_offline_then_recover":
            c.online=False
            assert g.release(T1,"g1:no-quorum",("common",)).status is Status.UNKNOWN
            assert g.audit("reader") is None
            counts["no_quorum_decisions"]+=1;counts["no_quorum_reads"]+=1
            c.online=True;g=Coordinator(cfg,nodes)
        check_family(g,"reader",fam,1,counts)
        prefix=set.intersection(*(set(f) for f in fam)) if mode=="PREFIX" else set()
        prefixes={"reader":sorted(prefix)} if mode=="PREFIX" else None
        r=g.recover("target",{"reader":1},{"reader":mode},prefixes)
        assert r is not None and r["generations"]["reader"]==2 and r["generations"]["other"]==1
        counts["recoveries"]+=1
        if mode!="KEEP":
            pool={f for f in subsets(FIELDS) if not f or world_safe(ws,f)}
            fam={f for f in pool if prefix<=f}
        check_family(g,"reader",fam,2,counts)
        check_family(g,"other",{frozenset()},1,counts)
        assert g.release(T1,"g1:stale",("common",)).status is Status.UNKNOWN
        counts["stale_fences"]+=1
        other=g.release(T3,"g1:other",("common",))
        assert other.status is Status.ALLOW
        counts["untouched_scope_allows"]+=1;check_family(g,"other",{frozenset({"common"})},1,counts)
        for i,fields in enumerate(SEQUENCE):
            expected=oracle(ws,fam,fields)
            p=g.release(T2,f"g2:p{i}",fields)
            assert p.status.name==expected,(history,mode,fault,fields,p.status,expected)
            counts["decisions"]+=1;counts[p.status.name]+=1;vector.append(p.status.name)
            for h in fam:
                # The oracle tested every possible world, not only the actual index.
                counts["family_world_checks"]+=len(ws)
                if expected=="ALLOW": assert world_safe(ws,h|set(fields))
            if expected=="ALLOW":
                assert dict(p.payload)=={f:ws[actual][f] for f in fields}
                fam={h|set(fields) for h in fam}
            else: assert not p.payload
            check_family(g,"reader",fam,2,counts)
    return vector

def run():
    counts=Counter();vectors={};matched=0
    for mi,ws in enumerate(MODELS):
        for history,mode,fault in product(HISTORIES,MODES,FAULTS):
            key=(mi,history,mode,fault)
            for actual in range(len(ws)):
                v=trace(ws,actual,history,mode,fault,counts)
                if key in vectors:
                    assert v==vectors[key];matched+=1
                else: vectors[key]=v
                counts["traces"]+=1
    counts["matched_actual_world_vectors"]=matched
    counts["baseline_vectors"]=len(vectors)
    return dict(sorted(counts.items()))

if __name__=="__main__":
    print(json.dumps(run(),sort_keys=True,indent=2))
