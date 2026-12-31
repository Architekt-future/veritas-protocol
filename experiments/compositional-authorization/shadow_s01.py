"""S0.1: fixed synthetic report integrity and Linux process-group cleanup.

S0 worker and A6 are unchanged. No production input, credentials or authority.
Run python -I -B shadow_s01.py all (Linux, trusted synthetic worker only).
"""
import argparse
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import tempfile
import time

# Under -I, import only the pinned local S0 worker, not a caller's Python path.
sys.path.insert(0, str(Path(__file__).resolve().parent))
import shadow_s0 as s0

NAMES = s0.NAMES
REPORT_KEYS = s0.REPORT_KEYS
TIMEOUT = s0.TIMEOUT
CLEANUP_TIMEOUT = 3.0
POLL = 0.01
# Exact fixed-corpus expectations from Luna's independent instrumentation:
# instrumentation-1.json at private reviewer commit 20bae95f...;
# not derived from candidate worker stdout or loaded from S0-results.json.
# Order: Node.readcert attempts, full-state encodings, emitted UTF-8 bytes.
FIXED_WORK = {
    "canary": (52, 13, 19471),
    "faults": (76, 14, 19396),
    "unique64": (256, 64, 225873),
    "unique256": (1024, 256, 2648474),
    "restart64": (384, 96, 303010),
}
WORK_KEYS = ("readcert", "state_serializations", "state_bytes")

def _validate(name, raw):
    if name not in NAMES:
        return None, "SCENARIO"
    r, reason = s0._validate(name, raw)
    if reason:
        return None, reason
    if tuple(r[k] for k in WORK_KEYS) != FIXED_WORK[name]:
        return None, "COUNTER_MISMATCH"
    return r, None

def _hold(name, reason):
    return s0._hold(name, reason)

def _peek(pid):
    """Observe direct child state without reaping; keep leader PID reserved.

    Single owner/reaper required: no other thread or SIGCHLD handler may reap
    this child. ECHILD => cleanup cannot be attested; never signal a recycled ID.
    """
    return os.waitid(os.P_PID, pid, os.WEXITED | os.WNOHANG | os.WNOWAIT)

def _await_exit(p, cancelled):
    deadline = time.monotonic() + TIMEOUT
    while True:
        if cancelled():
            return "CANCELLED"
        if _peek(p.pid) is not None:
            return None
        if time.monotonic() >= deadline:
            return "TIMEOUT"
        time.sleep(POLL)

def _live_group(pgid):
    """Linux /proc observation of *live* members of this exact process group.

    PID is still reserved by the unreaped direct child while this runs.
    Only trusted same-group descendants are in scope. Zombies are not live;
    their reaping by their actual parent/init is outside this check.
    """
    live = []
    for path in Path("/proc").iterdir():
        if not path.name.isdecimal():
            continue
        pid = int(path.name)
        try:
            if os.getpgid(pid) != pgid:
                continue
            stat = (path / "stat").read_bytes().rsplit(b") ", 1)[1].split()
            # stat fields after comm: state, ppid, pgrp, session...
            if int(stat[2]) == pgid and stat[0] not in (b"Z", b"X", b"x"):
                live.append(pid)
        except (FileNotFoundError, ProcessLookupError):
            continue
    return live

def _terminate_group(p):
    """All-exit cleanup before direct-child reap; bounded, fail closed.

    Never send a group signal once its leader could have been reaped. Outer
    container/cgroup teardown is still required for escaped groups, parent
    SIGKILL, kernel stalls, or untrusted children; this is not that guarantee.
    """
    proved = False
    try:
        # ChildProcessError implies no direct-child identity reservation:
        # do not address a potentially reused process group.
        _peek(p.pid)
        if os.getpgid(p.pid) == p.pid and os.getsid(p.pid) == p.pid:
            try:
                os.killpg(p.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            deadline = time.monotonic() + CLEANUP_TIMEOUT
            while _live_group(p.pid):
                if time.monotonic() >= deadline:
                    break
                time.sleep(POLL)
            else:
                proved = True
    except (OSError, ValueError, IndexError):
        pass
    finally:
        # If group cleanup could not be attested, attempt to stop only the
        # direct child, provided waitid still establishes its identity.
        # This is mitigation, never a successful group-cleanup attestation.
        if not proved:
            try:
                if _peek(p.pid) is None:
                    p.kill()
            except (OSError, subprocess.SubprocessError):
                pass
        # Even if group inspection fails, attempt bounded direct-child reap.
        # No group signal after this point. Do not retry with the old PGID.
        try:
            p.wait(timeout=CLEANUP_TIMEOUT)
        except (OSError, subprocess.SubprocessError):
            proved = False
    return proved and p.returncode is not None

def supervise(name, cancelled=lambda: False):
    if name not in NAMES:
        return _hold("invalid", "SCENARIO")
    if cancelled():
        return _hold(name, "CANCELLED")
    try:
        with tempfile.TemporaryDirectory(prefix="duck-s01-") as tmp:
            with tempfile.TemporaryFile(dir=tmp) as out:
                p = subprocess.Popen(
                    [sys.executable, "-I", "-B", str(Path(__file__).resolve()), "--worker", name],
                    cwd=tmp, env={"PATH": os.defpath, "LANG": "C.UTF-8", "HOME": tmp,
                                  "TMPDIR": tmp}, stdin=subprocess.DEVNULL,
                    stdout=out, stderr=subprocess.DEVNULL, close_fds=True,
                    start_new_session=True)
                reason = None
                descendants = False
                try:
                    reason = _await_exit(p, cancelled)
                    if reason is None:
                        # Unreaped leader is a zombie. Any remaining live
                        # member is an unexpected descendant, never a PASS.
                        descendants = bool(_live_group(p.pid))
                except KeyboardInterrupt:
                    reason = "CANCELLED"
                except (OSError, ValueError, IndexError, subprocess.SubprocessError):
                    reason = "SUPERVISOR_ERROR"
                finally:
                    cleaned = _terminate_group(p)
                if not cleaned:
                    return _hold(name, "CLEANUP")
                if cancelled():
                    return _hold(name, "CANCELLED")
                if reason:
                    return _hold(name, reason)
                if p.returncode:
                    return _hold(name, "WORKER_EXIT")
                if descendants:
                    return _hold(name, "DESCENDANTS")
                out.seek(0)
                data, reason = _validate(name, out.read(s0.MAX_REPORT + 1))
                if reason:
                    return _hold(name, reason)
                if cancelled():
                    return _hold(name, "CANCELLED")
                return {"status": "PASS", **data}
    except (OSError, ValueError, subprocess.SubprocessError):
        return _hold(name, "SUPERVISOR_ERROR")

def batch(names, cancelled=lambda: False):
    reports = []
    for name in names:
        r = supervise(name, cancelled)
        reports.append(r)
        if r["status"] != "PASS":
            break
    return {"mode": "SYNTHETIC_SHADOW_S01", "production_authority": False,
            "status": "PASS" if len(reports) == len(names) and reports and
                     all(r["status"] == "PASS" for r in reports) and not cancelled()
                     else "HOLD", "reports": reports}

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("scenario", choices=(*NAMES, "all"))
    parser.add_argument("--worker", action="store_true", help=argparse.SUPPRESS)
    args = parser.parse_args()
    if args.worker:
        if args.scenario not in NAMES:
            return 2
        print(json.dumps(s0.worker(args.scenario), sort_keys=True))
        return 0
    # Signal handlers set a flag, never asynchronously interrupt Popen or
    # cleanup. CLI runs in main thread; library callers can supply cancellation.
    stopped = False
    def cancel(signum, frame):
        nonlocal stopped
        stopped = True
    old = {sig: signal.signal(sig, cancel) for sig in (signal.SIGINT, signal.SIGTERM)}
    try:
        report = batch(NAMES if args.scenario == "all" else (args.scenario,), lambda: stopped)
        print(json.dumps(report, sort_keys=True, indent=2))
        return 0 if report["status"] == "PASS" else 1
    finally:
        for sig, handler in old.items():
            signal.signal(sig, handler)

if __name__ == "__main__":
    raise SystemExit(main())
