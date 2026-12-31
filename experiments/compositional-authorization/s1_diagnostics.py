"""Finite diagnostic vocabulary; no traceback or dynamic test identifier."""
import contextlib
import io
import json
from pathlib import Path
import sys
import unittest

CATEGORIES=(("failure_count","failures"),("error_count","errors"),("skip_count","skips"))
STATUS_CODES={"DISCOVERY_MISMATCH","INCOMPLETE_RUN","UNATTRIBUTED_RESULT","UNEXPECTED_RESULT","RUNNER_EXCEPTION"}
def strict_json(data):
    def pairs(xs):
        d={}
        for k,v in xs:
            if k in d: raise ValueError("duplicate key")
            d[k]=v
        return d
    def constant(_): raise ValueError("nonfinite")
    return json.loads(data,object_pairs_hook=pairs,parse_constant=constant)

def frozen(root):
    ids=strict_json((root/"S12-test-ids.json").read_bytes())
    if not isinstance(ids,list) or len(ids)!=185 or not all(type(x) is str for x in ids) or ids!=sorted(set(ids)):
        raise ValueError("frozen IDs")
    return frozenset(ids)

def status(code): return {"kind":"STATUS","code":code}
def success():
    return {"kind":"CASES","tests":185,"ok":True,"failure_count":0,"error_count":0,"skip_count":0,"failures":[],"errors":[],"skips":[]}
def valid(u,ids):
    if type(u) is not dict: return False
    if u.get("kind")=="STATUS":
        return set(u)=={"kind","code"} and type(u["code"]) is str and u["code"] in STATUS_CODES
    if set(u)!=set(success()) or u["kind"]!="CASES" or type(u["tests"]) is not int or u["tests"]!=len(ids) or type(u["ok"]) is not bool: return False
    seen=set();total=0
    for count,key in CATEGORIES:
        n=u[count];xs=u[key]
        if type(n) is not int or not 0<=n<=len(ids) or type(xs) is not list or len(xs)!=min(n,8):return False
        if not all(type(x) is str and x in ids for x in xs) or xs!=sorted(set(xs)) or seen.intersection(xs):return False
        seen.update(xs);total+=n
    return total<=len(ids) and u["ok"]==(u["failure_count"]==0 and u["error_count"]==0)

def flatten(suite):
    for case in suite:
        if isinstance(case,unittest.TestSuite):yield from flatten(case)
        else:yield case.id()
def summarize(r,ids):
    if r.testsRun!=len(ids):return status("INCOMPLETE_RUN")
    if r.expectedFailures or r.unexpectedSuccesses:return status("UNEXPECTED_RESULT")
    groups=[]
    for xs in (r.failures,r.errors,r.skipped):
        group=set()
        for case,_ in xs:
            x=getattr(case,"test_case",case).id()
            if x not in ids:return status("UNATTRIBUTED_RESULT")
            group.add(x)
        groups.append(group)
    failures,errors,skips=groups
    failures-=errors;skips-=errors|failures
    u=success()
    for (count,key),xs in zip(CATEGORIES,(failures,errors,skips)):
        u[count]=len(xs);u[key]=sorted(xs)[:8]
    u["ok"]=not (failures or errors)
    return u if valid(u,ids) and u["ok"]==r.wasSuccessful() else status("UNEXPECTED_RESULT")
def execute(root):
    ids=frozen(root)
    sys.path.insert(0,str(root))
    try:
        # Tests may print; do not emit source-controlled free text.
        with contextlib.redirect_stdout(io.StringIO()),contextlib.redirect_stderr(io.StringIO()):
            loader=unittest.TestLoader()
            suite=loader.discover(str(root))
            actual=list(flatten(suite))
            if loader.errors or len(actual)!=len(ids) or set(actual)!=ids:return status("DISCOVERY_MISMATCH")
            r=unittest.TextTestRunner(stream=io.StringIO()).run(suite)
        return summarize(r,ids)
    except Exception:return status("RUNNER_EXCEPTION")
if __name__=="__main__":
    u=execute(Path(sys.argv[1]).resolve())
    print(json.dumps(u,sort_keys=True))
    raise SystemExit(0 if u.get("ok") is True else 1)
