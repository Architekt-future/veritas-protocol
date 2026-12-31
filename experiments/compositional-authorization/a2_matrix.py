"""Finite authored A2 matrix: receipt schedule and actual-world independence.
No network, no real data, no production authority. Reproducible counts only.
"""
import json
from itertools import product, combinations
from collections import Counter
from fixture import WORLDS, FIELDS
from guard import Constraint, Status
from guard_a1 import Policy
from guard_a2 import Authority, wire

T1="synthetic-channel-one-0001"
T2="synthetic-channel-two-0002"
SEQUENCES=(
    (("r",("row",)),("c",("column",)),("h",("common",)),("r",("row",))),
    (("c",("column",)),("r",("row",)),("c",("column",)),("h",("common",))),
    (("r",("row","common")),("r",("row",)),("h",("common",)),("x",("identifier",))),
)
# policy schedules: no bump, same-rule bump, stricter then relax
REGIMES=("none","same","tighten-relax")


def test():
    out=Counter()
    status_baselines={}
    for s, seq in enumerate(SEQUENCES):
        for regime in REGIMES:
            for schedule in product(("lost","partial","full"), repeat=4):
                for actual in range(4):
                    a=Authority(worlds=WORLDS,actual_index=actual,audiences={"reader":(0,1,2,3)},
                                credentials={T1:"reader",T2:"reader"},
                                policy=Policy(1,FIELDS,(Constraint(("identifier",),2),)))
                    observer=a.receiver("reader")
                    reserved={}
                    version=1
                    minimum=2
                    reserved_fields=set()
                    out["traces"]+=1
                    with a._transaction(a.binding):
                        for j,((rid,fields),delivery) in enumerate(zip(seq,schedule)):
                            if j==1 and regime!="none":
                                version=2
                                minimum=3 if regime=="tighten-relax" else 2
                                a._policy(Policy(version,FIELDS,(Constraint(("identifier",),minimum),)))
                            if j==3 and regime=="tighten-relax":
                                version=3
                                minimum=1
                                a._policy(Policy(version,FIELDS,(Constraint(("identifier",),minimum),)))
                            old=reserved.get(rid)
                            before=a._head()
                            if old is not None:
                                expected=Status.ALLOW if old==(fields,version) else Status.UNKNOWN
                            else:
                                all_fields=reserved_fields|set(fields)
                                # Independent universal condition over equivalence by fields.
                                safe=all(sum(1 for w in WORLDS if all(w[f]==base[f] for f in all_fields))>=minimum
                                         for base in WORLDS)
                                expected=Status.ALLOW if safe else Status.BLOCK
                            p=a._prepare(T1 if j%2==0 else T2,rid,fields)
                            assert p.decision.status==expected
                            key=(s,regime,j)
                            first=status_baselines.setdefault(key,p.decision.status)
                            assert p.decision.status==first # independent of actual AND receipt schedule
                            out["global_status_comparisons"]+=1
                            out[p.decision.status.value]+=1
                            out["transitions"]+=1
                            if expected is not Status.ALLOW:
                                assert p.envelope is None and not p.decision.payload and a._head()==before
                                continue
                            assert p.decision.payload==tuple((f,WORLDS[actual][f]) for f in fields)
                            if old is None:
                                reserved[rid]=(fields,version)
                                reserved_fields.update(fields)
                                assert a._head()[0]==before[0]+1
                            else:
                                assert a._head()==before
                            # Every subset of all potential complete exposures (including
                            # lost/unconfirmed ones) is safe for the current admitted action.
                            IDs=tuple(reserved)
                            for n in range(len(IDs)+1):
                                for subset in combinations(IDs,n):
                                    emitted=set(f for name in subset for f in reserved[name][0])
                                    for base in WORLDS:
                                        compatible={w["identifier"] for w in WORLDS
                                                    if all(w[f]==base[f] for f in emitted)}
                                        assert len(compatible)>=minimum
                                        out["possible_history_checks"]+=1
                            data=wire(p.envelope.payload)
                            observed={"lost":b"","partial":data[:-1],"full":data}[delivery]
                            receipt=observer.observe(p.envelope,observed)
                            if delivery=="full":
                                assert receipt and a._accept(receipt)
                                tip=a._head()
                                assert a._accept(receipt) and a._head()==tip
                                out["complete_receipts"]+=1
                            else:
                                assert receipt is None
                                assert not a._accept(False)
                                out["incomplete_receipts"]+=1
    assert out["traces"]==2916
    assert out["transitions"]==11664
    return dict(out)

if __name__=="__main__":
    print(json.dumps(test(),sort_keys=True,indent=2))
