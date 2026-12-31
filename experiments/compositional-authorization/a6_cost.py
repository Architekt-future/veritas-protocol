"""Instrument actual local SQLite readcert calls, no latency/SLA inference.

Full cap tested on A6. A5 full-cap count explicitly extrapolated from tested
small caps, not executed. Output deterministic counters (no wall clock).
"""
from collections import Counter
import json
from tempfile import TemporaryDirectory
from unittest.mock import patch

from fixture import FIELDS,WORLDS
from test_guard_a5 import setup as setup_a5,T1,T2,T3
from guard import Status
from guard_a4 import Node,Config
from guard_a5 import open_epoch,provision_epoch
from guard_a6 import open_cached,provision_cached,VerifiedLineage

def count_fill(cap,warm):
    with TemporaryDirectory() as dp:
        l,_=setup_a5(dp,cap=cap)
        g=open_cached(dp,l) if warm else open_epoch(dp,l)
        counts=Counter()
        orig=Node.readcert
        def read(n,slot):
            counts["readcert"]+=1
            return orig(n,slot)
        with patch.object(Node,"readcert",read):
            for _ in range(cap):
                assert g.audit("reader") is not None
            before=counts["readcert"]
            assert g.audit("reader") is None
            assert g.release(T1,"g1:cap",("common",)).status is Status.UNKNOWN
            after_exhaust=counts["readcert"]-before
            cert=g.rotate()
            assert cert is not None and cert["slot"]==cap+1
            seal=counts["readcert"]-before-after_exhaust
            n=g.continuation(cert)
            if warm:
                provision_cached(dp,n);fresh=open_cached(dp,n)
            else:
                provision_epoch(dp,n);fresh=open_epoch(dp,n)
            assert fresh.release(T1,"g1:new",("row",)).status is Status.ALLOW
            assert fresh.release(T2,"g1:complement",("column",)).status is Status.BLOCK
            assert g.release(T1,"g1:old",("common",)).status is Status.UNKNOWN
            return {"cap":cap,"fill_readcert":before,"exhausted_two_calls_readcert":after_exhaust,
                    "seal_readcert":seal,"successor_works":True}

def count_churn(cap):
    with TemporaryDirectory() as dp:
        l,_=setup_a5(dp,cap=cap);v=VerifiedLineage(l)
        c=Counter();orig=Node.readcert
        def read(n,slot):
            c["readcert"]+=1
            return orig(n,slot)
        with patch.object(Node,"readcert",read):
            for _ in range(cap):
                g=open_cached(dp,v);assert g.audit("reader") is not None
        return {"cap":cap,"cold_each_call_readcert":c["readcert"]}

def count_one_restart(cap):
    with TemporaryDirectory() as dp:
        l,_=setup_a5(dp,cap=cap);v=VerifiedLineage(l)
        c=Counter();orig=Node.readcert;g=open_cached(dp,v)
        def read(n,slot):
            c["readcert"]+=1
            return orig(n,slot)
        with patch.object(Node,"readcert",read):
            for i in range(cap):
                if i==cap//2:g=open_cached(dp,v)
                assert g.audit("reader") is not None
        return {"cap":cap,"one_restart_readcert":c["readcert"]}

def count_lineage():
    with TemporaryDirectory() as dp:
        l,_=setup_a5(dp,cap=1)
        v=VerifiedLineage(l);rows=[]
        orig=Config.valid;c=Counter()
        def valid(cfg,cert,slot):
            c["check"]+=1
            return orig(cfg,cert,slot)
        for e in range(1,13):
            g=open_cached(dp,v);assert g.audit("reader") is not None
            cert=g.rotate();assert cert is not None
            with patch.object(Config,"valid",valid):
                c.clear();v=v.advance(cert);increment=c["check"]
                c.clear();provision_cached(dp,v)
                open_cached(dp,v);warm_open=c["check"]
                c.clear();open_cached(dp,v.lineage);cold_open=c["check"]
                c.clear();open_epoch(dp,v.lineage);a5_cold=c["check"]
            assert (increment,warm_open,cold_open,a5_cold)==(1,0,e,2*e)
            rows.append({"epochs":e,"a5_cold_checks":a5_cold,"a6_cold_checks":cold_open,
                         "a6_warm_open_checks":warm_open,"a6_append_checks":increment})
        return rows

def run(full=True):
    small=[]
    for cap in (2,4,8,16,32,64):
        a,b=count_fill(cap,False),count_fill(cap,True)
        assert a["fill_readcert"]==4*cap*(cap+1)//2
        assert b["fill_readcert"]==4*cap and b["exhausted_two_calls_readcert"]==0 and b["seal_readcert"]==4
        small.append({"cap":cap,"a5":a,"a6":b})
    out={"small_caps":small,"lineage_checks":count_lineage(),
         "a5_full_cap_extrapolated_readcert":4*4096*4097//2,
         "a5_full_cap_run":False}
    out["cold_worker_churn"]=[count_churn(c) for c in (2,4,8,16,32,64)]
    assert all(x["cold_each_call_readcert"]==4*x["cap"]*(x["cap"]+1)//2 for x in out["cold_worker_churn"])
    out["one_restart"]=count_one_restart(64)
    assert out["one_restart"]["one_restart_readcert"]==384
    if full:
        b=count_fill(4096,True)
        assert b["fill_readcert"]==16384 and b["seal_readcert"]==4
        out["a6_full_cap_actual"]=b
    return out

if __name__=="__main__":
    print(json.dumps(run(),sort_keys=True,indent=2))
