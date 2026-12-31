"""Actual local synthetic A5 primary / A6 shadow, not live Veritas traffic."""
import json
import sys
import tempfile
from pathlib import Path
from s2_observer import report

ROOT=Path(__file__).resolve().parent
# In release tree this is the pinned inherited experiment directory.
SRC=ROOT.parent/"compositional-authorization"
sys.path.insert(0,str(SRC))
from test_guard_a5 import setup,T1,T2,T3,T4
from guard_a6 import open_cached

OPERATIONS=((T1,"row","row"),(T2,"col","column"),(T1,"id","identifier"),
            (T2,"row","row"),(T3,"other","column"),(T4,"unknown","row"))

def run(shadow=False,tap_capacity=None):
    counters=[];decisions=[]
    with tempfile.TemporaryDirectory(prefix="s2-synthetic-") as d:
        path=Path(d)
        lineage,g=setup(path,cap=32)
        if shadow:g=open_cached(path,lineage)
        for i,(token,rid,field) in enumerate(OPERATIONS,1):
            # Primary decision completes before local bounded observation.
            decision=g.release(token,"g1:"+rid,(field,))
            decisions.append(decision)
            if tap_capacity is not None and len(counters)<tap_capacity:
                counters.append((i,decision.status.value))
        # Diagnostic readbacks compare logical synthetic state; no raw output.
        audit=[g.audit(scope) for scope in ("reader","other","unknown")]
    return decisions,audit,counters

def window(observed,shadow):
    events=[{"seq":i,"primary":s,"shadow":shadow[i-1].status.value}
            for i,s in observed]
    return report(json.dumps({"version":1,"expected":len(OPERATIONS),
                              "dropped":len(OPERATIONS)-len(observed),
                              "events":events}).encode())

def main():
    ordinary,oa,_=run()
    tapped,ta,seen=run(tap_capacity=len(OPERATIONS))
    full,fa,limited=run(tap_capacity=2)
    candidate,_,_=run(shadow=True)
    paired=ordinary==tapped==full and oa==ta==fa
    healthy=window(seen,candidate);overflow=window(limited,candidate)
    assert paired and healthy["status"]=="OBSERVED_WINDOW" and healthy["mismatches"]==0
    assert overflow["status"]=="INCOMPLETE" and overflow["missing"]==4
    print(json.dumps({"mode":"S2_SYNTHETIC_PREVIEW","production_authority":False,
                      "paired_primary_decision_payload_and_logical_audit_equal":paired,
                      "healthy":healthy,"full_buffer":overflow,
                      "live_stream":"NOT_CONNECTED"},sort_keys=True))
    return 0

if __name__=="__main__":raise SystemExit(main())
