"""Finite authored A5 replay, rotation, scope and availability matrix."""
from collections import Counter
from itertools import product
from tempfile import TemporaryDirectory
import json

from fixture import FIELDS,WORLDS
from test_guard_a5 import setup,T1,T2,T3,rotate
from guard_a5 import open_epoch,provision_epoch,META
from guard_a4 import LostReply
from guard import Status

MODELS=(WORLDS,tuple(w for i,w in enumerate(WORLDS) if i!=3))
HISTORIES=(("row",),("column",),("common",),("row","common"))
MODES=("KEEP","PREFIX","ENVELOPE")
FAULTS=("healthy","one_old_offline","unpublished_seal_rollback","no_quorum_then_restore")
CAP=8

# Direct finite world comparison; no guard decision helper.
def possible(ws,fields):
    return all(len({w["identifier"] for w in ws if all(w[f]==v[f] for f in fields)})>=2 for v in ws)

def family_status(ws,family,fields):
    x={possible(ws,f|set(fields)) for f in family}
    return "ALLOW" if x=={True} else "BLOCK" if x=={False} else "UNKNOWN"

def check(g,scope,fam,gen,counts):
    state=g.audit(scope)
    assert state is not None and state["generation"]==gen
    assert {frozenset(f) for f in state["family"]}==fam
    counts["scope_readbacks"]+=1

def trace(ws,actual,history,mode,fault,counts):
    vector=[]
    with TemporaryDirectory() as dp:
        l,g=setup(dp,cap=CAP,actual=actual,worlds=ws)
        old=g.nodes[0].path.read_bytes();fam={frozenset()}
        for i,field in enumerate(history):
            expected=family_status(ws,fam,(field,))
            p=g.release(T1,f"g1:h{i}",(field,));assert p.status.name==expected
            counts["history_operations"]+=1
            if expected=="ALLOW": fam={f|{field} for f in fam}
            vector.append(p.status.name)
        prefix=set.intersection(*(set(f) for f in fam)) if mode=="PREFIX" else set()
        prefixes={"reader":sorted(prefix)} if mode=="PREFIX" else None
        r=g.recover("target",{"reader":1},{"reader":mode},prefixes)
        assert r is not None;counts["targeted_recoveries"]+=1
        if mode!="KEEP":
            from itertools import combinations
            pool={frozenset(c) for n in range(len(FIELDS)+1) for c in combinations(FIELDS,n)
                  if not c or possible(ws,c)}
            fam={f for f in pool if prefix<=f}
        check(g,"reader",fam,2,counts);check(g,"other",{frozenset()},1,counts)
        for _ in range(CAP-len(history)-3): assert g.audit("reader") is not None;counts["audit_fill"]+=1
        assert g.audit("reader") is None;counts["cap_exhausted_audit"]+=1
        assert g.release(T1,"g2:cap",("common",)).status is Status.UNKNOWN
        counts["cap_exhausted_release"]+=1
        members=("A1","B0","C0","D0")
        if fault=="one_old_offline":
            g.nodes[0].online=False
        elif fault=="unpublished_seal_rollback":
            g.nodes[3].online=False
            def fail(_): raise LostReply("seal unpublished")
            g.after_votes=fail
            assert g.rotate(members) is None
            g.nodes[0].path.write_bytes(old)
            g=open_epoch(dp,l);g.nodes[2].online=False
            counts["unpublished_seals_reconciled"]+=1
        elif fault=="no_quorum_then_restore":
            g.nodes[1].online=g.nodes[2].online=False
            assert g.rotate(members) is None
            counts["no_old_quorum_holds"]+=1
            g.nodes[1].online=True
        n,h,cert=rotate(dp,l,g,members)
        assert cert["slot"]==CAP+1
        assert json.loads(n.current().initial)[META]["offset"]==CAP+1
        counts["reserved_seals"]+=1
        assert g.release(T1,"g2:stale",("common",)).status is Status.UNKNOWN
        counts["sealed_epoch_fences"]+=1
        check(h,"reader",fam,2,counts);check(h,"other",{frozenset()},1,counts)
        assert h.release(T1,"g1:stale",("common",)).status is Status.UNKNOWN
        counts["old_scope_generation_fences"]+=1
        for i,fields in enumerate((("column",),("row",))):
            expected=family_status(ws,fam,fields)
            p=h.release(T2,f"g2:x{i}",fields);assert p.status.name==expected
            counts["decisions"]+=1;counts[expected]+=1;vector.append(expected)
            counts["family_world_checks"]+=len(fam)*len(ws)
            if expected=="ALLOW":
                assert dict(p.payload)=={f:ws[actual][f] for f in fields}
                fam={f|set(fields) for f in fam}
            else: assert not p.payload
            check(h,"reader",fam,2,counts)
        assert h.release(T3,"g1:other",("common",)).status is Status.ALLOW
        counts["untouched_scope_allows"]+=1
        # Rotate again at cap, after a newly named identity has become unavailable.
        h.nodes[1].online=False
        n2,k,cert2=rotate(dp,n,h,("A1","B2","C0","D0"))
        counts["reserved_seals"]+=1
        assert cert2["slot"]==CAP+1
        assert json.loads(n2.current().initial)[META]["offset"]==2*(CAP+1)
        assert h.release(T1,"g2:stale2",("common",)).status is Status.UNKNOWN
        counts["sealed_epoch_fences"]+=1
        check(k,"reader",fam,2,counts);check(k,"other",{frozenset({"common"})},1,counts)
        for i,fields in enumerate((("common",),("identifier",))):
            expected=family_status(ws,fam,fields)
            p=k.release(T2,f"g2:y{i}",fields);assert p.status.name==expected
            counts["decisions"]+=1;counts[expected]+=1;vector.append(expected)
            counts["family_world_checks"]+=len(fam)*len(ws)
            if expected=="ALLOW":
                assert dict(p.payload)=={f:ws[actual][f] for f in fields}
                fam={f|set(fields) for f in fam}
            else: assert not p.payload
            check(k,"reader",fam,2,counts)
        assert len(n2.proofs)==2
        counts["two_proof_chains"]+=1
    return vector

def retention_probe():
    # Identical slot budgets; distinguish read traffic from unique request metadata.
    result={}
    for mode in ("read_only","unique_reservations"):
        with TemporaryDirectory() as dp:
            lineage,g=setup(dp,cap=CAP)
            samples=[]
            for e in range(6):
                for i in range(CAP):
                    if mode=="read_only": assert g.audit("reader") is not None
                    else: assert g.release(T1,f"g1:e{e}:r{i}",("common",)).status is Status.ALLOW
                lineage,g,cert=rotate(dp,lineage,g)
                assert cert["slot"]==CAP+1
                state=json.loads(lineage.current().initial);state.pop(META)
                samples.append({"epoch":e+1,
                                "semantic_state_bytes":len(json.dumps(state,sort_keys=True,separators=(",",":"))),
                                "reservations":len(state["reservations"]["reader"]),
                                "proof_chain_bytes":sum(len(p) for p in lineage.proofs),
                                "sealed_slots":cert["slot"]})
            result[mode]=samples
    return result

def run():
    counts=Counter();vectors={}
    for mi,ws in enumerate(MODELS):
        for history,mode,fault in product(HISTORIES,MODES,FAULTS):
            key=(mi,history,mode,fault)
            for actual in range(len(ws)):
                v=trace(ws,actual,history,mode,fault,counts)
                if key in vectors:
                    assert v==vectors[key];counts["matched_actual_world_vectors"]+=1
                else: vectors[key]=v
                counts["traces"]+=1
    counts["baseline_vectors"]=len(vectors)
    return {**dict(sorted(counts.items())), "retention_probe":retention_probe()}
if __name__=="__main__":
    print(json.dumps(run(),sort_keys=True,indent=2))
