"""Rehearse on a disposable LOCAL PostgreSQL server; no real calls or credentials."""
from concurrent.futures import ThreadPoolExecutor
import os
from pathlib import Path
import re
import subprocess
import sys
import uuid

client, port = sys.argv[1:]
if not re.fullmatch(r"[0-9]{1,5}", port):
    raise SystemExit("Expected a numeric port for a disposable loopback server.")
schema = "luna_rehearsal_" + uuid.uuid4().hex
base = [client, "-X", "-w", "-h", "127.0.0.1", "-p", port,
        "-U", os.environ.get("USER", "agent"), "-d", "veritas_disposable_lab",
        "-Aqt", "-v", "ON_ERROR_STOP=1"]
# Do not inherit credentials, alternate destinations, or psql startup config.
env = {k: os.environ[k] for k in ("PATH", "LD_LIBRARY_PATH") if k in os.environ}
env["PGCONNECT_TIMEOUT"] = "4"
ddl = Path(__file__).with_name("pg-rehearsal.sql").read_text()


def psql(sql, *, failed=False, search=True):
    queries = ["-c", sql]
    if search:
        queries = ["-c", f"SET search_path TO {schema}, pg_catalog", *queries]
    r = subprocess.run([*base, *queries], env=env, text=True, capture_output=True, timeout=15)
    if failed:
        assert r.returncode != 0, r
        return r.stderr
    if r.returncode:
        raise subprocess.CalledProcessError(r.returncode, r.args, r.stdout, r.stderr)
    return r.stdout.strip()


def reset():
    psql(f"DROP SCHEMA IF EXISTS {schema} CASCADE; CREATE SCHEMA {schema}", search=False)
    psql(ddl)


def reserve(slot):
    assert slot in ("arena", "cap-control", "paused-continuity")
    return psql(f"SELECT reserve('{slot}')")


def parallel(slots):
    with ThreadPoolExecutor(max_workers=len(slots)) as pool:
        return sorted(pool.map(reserve, slots))


if psql("SELECT marker FROM public.veritas_disposable_lab_guard", search=False) != "local-only":
    raise SystemExit("Refusing to run without the disposable lab marker.")

try:
    reset()
    assert parallel(["arena"] * 8) == ["already_claimed"] * 7 + ["reserved"]
    assert psql("SELECT count(*) FROM claims") == "1"
    assert psql("SELECT count(*) FROM events") == "1"
    assert psql("SELECT remaining FROM cap") == "0"
    print("PASS eight connections share one reservation")

    reset()
    assert parallel(["arena", "cap-control"]) == ["cap_exhausted", "reserved"]
    assert psql("SELECT coalesce(sum(ceiling), 0) FROM claims") == "64512"
    assert reserve("paused-continuity") == "no_grant"
    print("PASS two distinct slots compete for the same cap")

    reset()
    psql("ALTER TABLE events ADD CHECK(event <> 'claimed')")
    assert "check constraint" in psql("SELECT reserve('arena')", failed=True)
    assert psql("SELECT remaining FROM cap") == "64512"
    assert psql("SELECT count(*) FROM claims") == "0"
    print("PASS failed first audit write rolls back both reservation and budget")

    reset()
    assert reserve("arena") == "reserved"
    # This separate process commits a start marker, then exits without a result.
    psql("INSERT INTO events VALUES ('arena', 'recognition-1', 'started')")
    assert reserve("arena") == "already_claimed"
    assert psql("SELECT count(*) FROM events WHERE event='started'") == "1"
    psql("ALTER TABLE events ADD CHECK(case_id <> 'recognition-2')")
    invoked = []
    try:
        psql("INSERT INTO events VALUES ('arena', 'recognition-2', 'started')")
        invoked.append("mock")
    except subprocess.CalledProcessError:
        pass
    assert invoked == []
    print("PASS committed start survives exit; failed journal does not dispatch")
finally:
    psql(f"DROP SCHEMA IF EXISTS {schema} CASCADE", search=False)
