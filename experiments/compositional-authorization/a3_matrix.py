"""Finite actual A3 witness state-transition matrix; authored independent oracle.
Each trace has its own real temporary witness file. No worker/transport I/O in
matrix (adapter & process/fault boundaries tested separately).
"""
from collections import Counter
from itertools import product,combinations
from pathlib import Path
import tempfile,json
from guard import Constraint,Status
from guard_a1 import Policy
from guard_a3 import Witness

T="synthetic-channel-one-0001"
FIELDS=("row","column","common","identifier")
WORLDS={
 "balanced":tuple(dict(row=r,column=c,identifier=r+c,common="same") for r,c in product("AB","XY")),
 "asymmetric":tuple(dict(row=r,column=c,identifier=f"{r}{c}{i}",common="same")
                    for r,c,n in (("A","X",2),("A","Y",2),("B","X",2),("B","Y",1)) for i in range(n)),
}
HISTORIES=tuple(frozenset(v) for n in range(4) for v in combinations(("row","column","common"),n)
                if not {"row","column"}<=set(v))
SEQS=(("common","row","column"),("column","row","common"),
      ("row","column","common"),("identifier","common","row"))
MODES=("KEEP","PREFIX","ENVELOPE")

def oracle(worlds,fields):
    # independently enumerate distinct compatible IDs for each world
    return all(len({w["identifier"] for w in worlds if all(w[f]==x[f] for f in fields)})>=2 for x in worlds)

def run():
    totals=Counter();modes={m:Counter() for m in MODES};vectors={}
    with tempfile.TemporaryDirectory() as td:
        root=Path(td)
        for label,worlds in WORLDS.items():
            assert all(oracle(worlds,f) for f in HISTORIES)
            for i,history in enumerate(HISTORIES):
                for mode in MODES:
                    for j,seq in enumerate(SEQS):
                        for actual in range(len(worlds)):
                            filename=root/f"{label}-{i}-{mode}-{j}-{actual}.db"
                            w,b=Witness.create(filename,worlds=worlds,actual_index=actual,
                                              audiences={"r":tuple(range(len(worlds)))},credentials={T:"r"},
                                              policy=Policy(1,FIELDS,(Constraint(("identifier",),2),)))
                            with w._transaction(b,1) as s:
                                for k,f in enumerate(sorted(history)):
                                    assert w._prepare(s,T,f"g1:{k}",(f,)).decision.status is Status.ALLOW
                            if mode=="KEEP":
                                family={history};w.recover(b,"recover",1,mode)
                            elif mode=="PREFIX":
                                prefix=frozenset(sorted(history)[:1])
                                family={f for f in HISTORIES if prefix<=f}
                                w.recover(b,"recover",1,mode,{"r":list(prefix)})
                            else:
                                family=set(HISTORIES);w.recover(b,"recover",1,mode)
                            truth=history
                            totmode=modes[mode]
                            totals["traces"]+=1;totmode["traces"]+=1
                            for k,f in enumerate(seq):
                                assert truth in family
                                assert set(map(frozenset,w.audit(b,"r")["family"]))==family
                                totals["candidate_history_evaluations"]+=len(family)
                                results={oracle(worlds,h|{f}) for h in family}
                                expected={frozenset({True}):Status.ALLOW,frozenset({False}):Status.BLOCK,
                                          frozenset({True,False}):Status.UNKNOWN}[frozenset(results)]
                                with w._transaction(b,2) as s:
                                    seq_before=s["seq"]
                                    p=w._prepare(s,T,f"g2:{k}",(f,))
                                    assert p.decision.status==expected
                                    if expected==Status.ALLOW:
                                        assert oracle(worlds,truth|{f})
                                        assert p.decision.payload==((f,worlds[actual][f]),)
                                        assert s["seq"]==seq_before+1
                                        family={h|{f} for h in family};truth=truth|{f}
                                        assert set(map(frozenset,s["family"]["r"]))==family
                                    else:
                                        assert p.envelope is None and not p.decision.payload and s["seq"]==seq_before
                                baseline=vectors.setdefault((label,i,mode,j,k),expected)
                                assert baseline==p.decision.status
                                totals["status_baseline_checks"]+=1
                                totals["steps"]+=1;totmode["steps"]+=1
                                totals[expected.value]+=1;totmode[expected.value]+=1
                            filename.unlink()
    assert totals["traces"]==792 and totals["steps"]==2376
    return {"totals":dict(totals),"modes":{k:dict(v) for k,v in modes.items()},
            "interpretation":"author-designed finite transition checks of actual durable witness, not independent review"}

if __name__=="__main__":
    print(json.dumps(run(),sort_keys=True,indent=2))
