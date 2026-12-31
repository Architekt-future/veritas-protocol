"""S2 passive offline observer. No primary/API/DB/network clients or authority.

Input is one externally prepared, already sanitized window of decision pairs.
This tool cannot establish source provenance, producer completeness or semantic
equivalence. In particular it never turns HTTP status into ALLOW/BLOCK.
"""
import json
import sys

MAX_EVENTS = 128
MAX_BYTES = 65536
STATUSES = frozenset(("ALLOW", "BLOCK", "UNKNOWN"))

def _pairs(xs):
    out = {}
    for k,v in xs:
        if k in out:
            raise ValueError("duplicate key")
        out[k]=v
    return out

def _fail_constant(_):
    raise ValueError("nonfinite")

def report(data):
    base={"mode":"S2_PASSIVE_WINDOW","production_authority":False,
          "source_completeness":"UNKNOWN","semantic_mapping":"UNVERIFIED",
          "primary_control":False}
    if not data:
        return {**base,"status":"NO_STREAM","comparison":"UNKNOWN","events":0}
    try:
        if len(data)>MAX_BYTES: raise ValueError("size")
        obj=json.loads(data,object_pairs_hook=_pairs,parse_constant=_fail_constant)
        if type(obj) is not dict or set(obj)!={"version","expected","dropped","events"}:
            raise ValueError("schema")
        n=obj["expected"];d=obj["dropped"];events=obj["events"]
        if type(obj["version"]) is not int or obj["version"]!=1: raise ValueError("version")
        if type(n) is not int or not 1<=n<=MAX_EVENTS or type(d) is not int or not 0<=d<=n:
            raise ValueError("budget")
        if type(events) is not list or len(events)>n or len(events)+d>n:
            raise ValueError("counts")
        seen=set();counts={k:0 for k in sorted(STATUSES)}
        matched=mismatch=unpaired=0
        for e in events:
            if type(e) is not dict or set(e)!={"seq","primary","shadow"}: raise ValueError("schema")
            seq=e["seq"];p=e["primary"];s=e["shadow"]
            if type(seq) is not int or not 1<=seq<=n or seq in seen: raise ValueError("sequence")
            if type(p) is not str or p not in STATUSES: raise ValueError("primary")
            if s is not None and (type(s) is not str or s not in STATUSES): raise ValueError("shadow")
            seen.add(seq);counts[p]+=1
            if s is None:unpaired+=1
            elif p==s:matched+=1
            else:mismatch+=1
        missing=n-len(seen)
        complete=missing==0 and d==0 and unpaired==0
        status="DIVERGENCE" if mismatch else "OBSERVED_WINDOW" if complete else "INCOMPLETE"
        comparison="DISAGREEMENT" if mismatch else "MATCHED_DECLARED_WINDOW" if complete else "UNKNOWN"
        return {**base,"status":status,"comparison":comparison,"expected":n,
                "events":len(seen),"reported_dropped":d,"missing":missing,
                "unpaired":unpaired,"matched":matched,"mismatches":mismatch,
                "primary_counts":counts}
    except (ValueError,TypeError,UnicodeError,RecursionError):
        return {**base,"status":"REJECTED","comparison":"UNKNOWN","events":0}

def main():
    # One finite window supplied by operator, no background reader or retries.
    out=report(sys.stdin.buffer.read(MAX_BYTES+1))
    print(json.dumps(out,sort_keys=True))
    return 0 if out["status"] in ("OBSERVED_WINDOW","NO_STREAM") else 1

if __name__=="__main__":
    raise SystemExit(main())
