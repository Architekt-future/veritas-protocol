"""Best-effort passive tap of existing token-gate outcomes, not A6 authorization.

No request, token, identity, route, timestamps or payload crosses this boundary.
No API, database writes, external calls or changes to the decision. Aggregate local
operator logs only; no public endpoint. A bounded daemon may lose observations.
"""
import json
import logging
import os
import queue
import threading
import time

from s2_observer import report

_ENABLED = os.getenv("S2_AUTH_OBSERVE", "1") == "1"
_queue = queue.Queue(maxsize=128)
_start_lock = threading.Lock()
_worker = None
_log = logging.getLogger("gunicorn.error")
_BATCH = 32
_INTERVAL = 60.0


def _emit(statuses):
    data = {"version": 1, "expected": len(statuses), "dropped": 0,
            "events": [{"seq": i, "primary": s, "shadow": None}
                       for i, s in enumerate(statuses, 1)]}
    result = report(json.dumps(data).encode("utf-8"))
    result.update(source="VERITAS_EXPERIMENT_TOKEN_GATE",
                  admission="BEST_EFFORT", dropped_total="UNKNOWN",
                  window_scope="ACCEPTED_EVENTS_ONLY",
                  observer_isolation="IN_PROCESS",
                  semantic_mapping="UNVERIFIED")
    _log.info("S2_AUTH_OBSERVATION %s", json.dumps(result, sort_keys=True))


def _consume():
    while True:
        first = _queue.get()
        window = [first]
        deadline = time.monotonic() + _INTERVAL
        while len(window) < _BATCH:
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                break
            try:
                window.append(_queue.get(timeout=remaining))
            except queue.Empty:
                break
        try:
            _emit(window)
        except Exception:
            # Observer-side failures never affect a gate or trigger retries.
            pass


def observe_decision(allowed):
    """Call only after a gate has computed its actual bool; no result is used."""
    global _worker
    if not _ENABLED or type(allowed) is not bool:
        return
    try:
        # Non-blocking startup arbitration; if unavailable this event is lost.
        if _worker is None or not _worker.is_alive():
            if not _start_lock.acquire(blocking=False):
                return
            try:
                if _worker is None or not _worker.is_alive():
                    worker = threading.Thread(target=_consume, daemon=True,
                                              name="s2-auth-observer")
                    worker.start()
                    _worker = worker
            finally:
                _start_lock.release()
        _queue.put_nowait("ALLOW" if allowed else "BLOCK")
    except Exception:
        pass
