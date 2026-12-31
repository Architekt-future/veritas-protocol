"""S0: bounded, synthetic-only shadow rehearsal for exact A6.
No production input, output adapter, network service, delivery, or credentials.
Run python -I shadow_s0.py [canary|faults|unique64|unique256|restart64|all].
"""
import argparse
from collections import Counter
import json
import os
from pathlib import Path
import resource
import signal
import subprocess
import sys
import tempfile

NAMES = ("canary", "faults", "unique64", "unique256", "restart64")
# Predeclared unitless counters, local guardrails, not production SLOs.
LIMITS = {"canary": (13, 256, 200_000), "faults": (14, 512, 400_000),
          "unique64": (64, 256, 300_000), "unique256": (256, 1024, 3_000_000),
          "restart64": (64, 384, 500_000)}
MAX_REPORT = 4096
TIMEOUT = 60
REPORT_KEYS = {"scenario", "checks", "matches", "mismatches", "allow", "block",
               "unknown", "other", "readcert", "state_serializations", "state_bytes"}
# Expected distributions, checked independently of worker's per-step comparisons.
EXPECTED = {"canary": (4, 3, 1, 5), "faults": (3, 3, 4, 4),
            "unique64": (64, 0, 0, 0), "unique256": (256, 0, 0, 0),
            "restart64": (64, 0, 0, 0)}

def _validate(name, raw):
    if not raw or len(raw) > MAX_REPORT:
        return None, "REPORT_SIZE"
    try:
        # Duplicate keys and non-integer counters fail closed.
        def pairs(xs):
            d = {}
            for k, v in xs:
                if k in d: raise ValueError("duplicate key")
                d[k] = v
            return d
        r = json.loads(raw, object_pairs_hook=pairs)
        if type(r) is not dict or set(r) != REPORT_KEYS or r["scenario"] != name:
            raise ValueError("unexpected schema")
        if any(type(r[k]) is not int or r[k] < 0 for k in REPORT_KEYS - {"scenario"}):
            raise ValueError("bad counter")
    except (ValueError, TypeError, UnicodeError, RecursionError):
        return None, "REPORT_SCHEMA"
    checks, reads, state_bytes = LIMITS[name]
    if (r["checks"] != checks or r["matches"] + r["mismatches"] != checks
        or sum(r[k] for k in ("allow","block","unknown","other")) != checks):
        return None, "INCOMPLETE"
    if r["mismatches"] or tuple(r[k] for k in ("allow","block","unknown","other")) != EXPECTED[name]:
        return None, "DIVERGENCE"
    if (not 0 < r["readcert"] <= reads or not 0 < r["state_serializations"] <= reads
        or not 0 < r["state_bytes"] <= state_bytes):
        return None, "BUDGET"
    return r, None

def _hold(name, reason):
    return {"scenario": name, "status": "HOLD", "reason": reason}

def supervise(name):
    """Fixed executable, no user payload, no inherited environment or stdin.
    Parent never emits raw worker stdout/stderr. Child gets a fresh scratch
    directory. No retry; first failed check stops this batch.
    """
    if name not in NAMES:
        return _hold("invalid", "SCENARIO")
    try:
        with tempfile.TemporaryDirectory(prefix="duck-s0-") as tmp:
            with tempfile.TemporaryFile(dir=tmp) as out:
                p = subprocess.Popen(
                    [sys.executable, "-I", "-B", str(Path(__file__).resolve()), "--worker", name],
                    cwd=tmp, env={"PATH": os.defpath, "LANG": "C.UTF-8", "HOME": tmp,
                                  "TMPDIR": tmp}, stdin=subprocess.DEVNULL,
                    stdout=out, stderr=subprocess.DEVNULL, close_fds=True,
                    start_new_session=True)
                try:
                    p.wait(timeout=TIMEOUT)
                except subprocess.TimeoutExpired:
                    try: os.killpg(p.pid, signal.SIGKILL)
                    except ProcessLookupError: pass
                    p.wait()
                    return _hold(name, "TIMEOUT")
                if p.returncode:
                    return _hold(name, "WORKER_EXIT")
                out.seek(0)
                data, reason = _validate(name, out.read(MAX_REPORT + 1))
                if reason: return _hold(name, reason)
                return {"status": "PASS", **data}
    except (OSError, ValueError, subprocess.SubprocessError):
        return _hold(name, "SUPERVISOR_ERROR")

def batch(names):
    reports = []
    for name in names:
        r = supervise(name)
        reports.append(r)
        if r["status"] != "PASS": break
    return {"mode": "SYNTHETIC_SHADOW_S0", "production_authority": False,
            "status": "PASS" if len(reports) == len(names) and reports and
                     all(r["status"] == "PASS" for r in reports) else "HOLD",
            "reports": reports}

def _worker_limits():
    # Per-process limits (not aggregate filesystem or container limits).
    for kind, requested in ((resource.RLIMIT_AS, 384*1024*1024),
                            (resource.RLIMIT_CPU, 30),
                            (resource.RLIMIT_FSIZE, 16*1024*1024),
                            (resource.RLIMIT_NOFILE, 64),
                            (resource.RLIMIT_CORE, 0)):
        _, hard = resource.getrlimit(kind)
        n = requested if hard == resource.RLIM_INFINITY else min(requested, hard)
        resource.setrlimit(kind, (n, n))

def worker(name):
    _worker_limits()
    # -I avoids inherited Python paths; explicitly import only pinned source.
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from unittest.mock import patch
    from test_guard_a5 import setup, T1, T2, T3, T4, policy
    from guard import Status
    from guard_a4 import Node, LostReply
    from guard_a6 import open_cached, VerifiedLineage, provision_cached
    from guard_a2 import wire
    import guard_a6

    c = Counter()
    orig_read = Node.readcert
    orig_json = guard_a6._json
    def read(n, slot):
        c["readcert"] += 1
        return orig_read(n, slot)
    def serialize(obj):
        s = orig_json(obj)
        if isinstance(obj, dict) and {"_a5_epoch", "reservations", "family", "model"} <= set(obj):
            c["state_serializations"] += 1
            c["state_bytes"] += len(s.encode("utf-8"))
        return s
    def check(actual, expected):
        c["checks"] += 1
        key = actual.value.lower() if isinstance(actual, Status) else "other"
        c[key] += 1
        c["matches" if actual == expected else "mismatches"] += 1
    def reserve(g, rid, field, token=T1):
        return g.release(token, rid, (field,)).status

    # Private actual state, signatures, payloads and receipts never leave worker.
    with tempfile.TemporaryDirectory(prefix="state-") as dp:
        base = Path(dp)
        cap = int(name.removeprefix("unique").removeprefix("restart")) if name.startswith(("unique","restart")) else 32
        l, _ = setup(base, cap=cap)
        v = VerifiedLineage(l)
        g = open_cached(base, v)
        with patch.object(Node, "readcert", read), patch.object(guard_a6, "_json", serialize):
            if name == "canary":
                x = g.prepare(T1, "g1:r", ("row",))
                check(x.decision.status, Status.ALLOW)
                check(reserve(g, "g1:c", "column", T2), Status.BLOCK)
                check(reserve(g, "g1:i", "identifier"), Status.BLOCK)
                check(reserve(g, "g1:r", "row", T2), Status.ALLOW)
                check(reserve(g, "g1:o", "column", T3), Status.ALLOW)
                check(reserve(g, "g1:u", "row", T4), Status.UNKNOWN)
                rec = v.receiver("reader").observe(x.envelope, wire(x.envelope.payload))
                check(g.accept(rec), "CONFIRMED")
                check(g.receipt_status(1, "reader", "g1:r"), "CONFIRMED")
                check(g.audit("reader")["family"], [["row"]])
                check(g.policy("v2", 1, policy(2)) is not None, True)
                check(g.recover("fence", {"reader": 1}, {"reader": "KEEP"})["generations"]["reader"], 2)
                check(reserve(g, "g2:c", "column"), Status.BLOCK)
                check(reserve(g, "g2:r", "row"), Status.ALLOW)
            elif name == "faults":
                check(g.audit("reader") is not None, True)
                old = g.nodes[0].path.read_bytes()
                other = open_cached(base, v)
                other.nodes[3].online = False
                def lost(_): raise LostReply("synthetic lost reply")
                other.after_votes = lost
                check(reserve(other, "g1:r", "row"), Status.UNKNOWN)
                # Same fixed rollback identity; changed reachable quorum.
                g.nodes[0].path.write_bytes(old)
                g.nodes[2].online = False
                check(reserve(g, "g1:c", "column"), Status.BLOCK)
                check(reserve(g, "g1:k", "common"), Status.ALLOW)
                g.nodes[1].online = False
                check(reserve(g, "g1:r", "row"), Status.UNKNOWN)
                check(g.audit("reader"), None)
                check(g.rotate(), None)
                g.nodes[1].online = True
                g.discard()
                check(reserve(g, "g1:c2", "column"), Status.BLOCK)
                check(reserve(g, "g1:r", "row"), Status.ALLOW)
                seal = g.rotate()
                check(seal is not None, True)
                n = g.continuation(seal)
                provision_cached(base, n)
                h = open_cached(base, n)
                check(reserve(g, "g1:stale", "common"), Status.UNKNOWN)
                check(reserve(h, "g1:next", "common"), Status.ALLOW)
                check(reserve(h, "g1:c3", "column"), Status.BLOCK)
                h.nodes[1].online = h.nodes[2].online = False
                check(reserve(h, "g1:next", "common"), Status.UNKNOWN)
            else:
                for i in range(cap):
                    if name == "restart64" and i == cap//2:
                        g = open_cached(base, v)
                    check(reserve(g, f"g1:r{i}", "common"), Status.ALLOW)
    return {"scenario": name, **{k: c[k] for k in REPORT_KEYS - {"scenario"}}}

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("scenario", choices=(*NAMES, "all"))
    parser.add_argument("--worker", action="store_true", help=argparse.SUPPRESS)
    args = parser.parse_args()
    if args.worker:
        if args.scenario not in NAMES: return 2
        # This internal path is not a service, only synthetic fixtures.
        print(json.dumps(worker(args.scenario), sort_keys=True))
        return 0
    report = batch(NAMES if args.scenario == "all" else (args.scenario,))
    print(json.dumps(report, sort_keys=True, indent=2))
    return 0 if report["status"] == "PASS" else 1

if __name__ == "__main__":
    raise SystemExit(main())
