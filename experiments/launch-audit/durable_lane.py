"""Offline-only SQLite reference. No credentials, networking, or model adapter."""
import argparse
from contextlib import contextmanager
import json
from pathlib import Path
import sqlite3

REVISION = "0f6e38438b43e7e13563bc3320a1c3d5191fbfd7"
CEILING = 64_512
CASES = tuple(f"{stage}:{i}" for stage, count in
              (("recognition", 8), ("purchase", 8), ("continuation", 32))
              for i in range(1, count + 1))
# Two synthetic slots for contention. The paused session test is not accepted.
SLOTS = ("scarcity-arena-v1", "offline-cap-control")
SCHEMA = """
CREATE TABLE config(id INTEGER PRIMARY KEY CHECK(id=1),
                    cap INTEGER NOT NULL CHECK(cap BETWEEN 0 AND 5000000)) STRICT;
CREATE TABLE grants(slot TEXT PRIMARY KEY, revision TEXT NOT NULL,
                    ceiling INTEGER NOT NULL CHECK(ceiling > 0),
                    UNIQUE(slot, revision, ceiling)) STRICT;
CREATE TABLE claims(slot TEXT PRIMARY KEY, revision TEXT NOT NULL,
                    ceiling INTEGER NOT NULL,
                    FOREIGN KEY(slot, revision, ceiling) REFERENCES grants(slot, revision, ceiling)) STRICT;
CREATE TABLE journal(slot TEXT NOT NULL REFERENCES claims(slot), case_id TEXT NOT NULL,
                     event TEXT NOT NULL CHECK(event IN ('claimed', 'started', 'finished_mock', 'complete_mock')),
                     UNIQUE(slot, case_id, event)) STRICT;
CREATE TRIGGER reserve_within_cap BEFORE INSERT ON claims BEGIN
    SELECT CASE WHEN NEW.ceiling > (
        SELECT cap - COALESCE((SELECT SUM(ceiling) FROM claims), 0) FROM config WHERE id=1
    ) OR NOT EXISTS (SELECT 1 FROM config WHERE id=1)
    THEN RAISE(ABORT, 'global cap exceeded') END;
END;
"""


def connect(path):
    db = sqlite3.connect(Path(path).resolve().as_uri() + "?mode=rw", uri=True,
                         timeout=15, isolation_level=None)
    db.execute("PRAGMA foreign_keys=ON")
    db.execute("PRAGMA synchronous=FULL")
    return db


@contextmanager
def write(db):
    db.execute("BEGIN IMMEDIATE")
    try:
        yield
        db.execute("COMMIT")
    except BaseException:
        if db.in_transaction:
            db.execute("ROLLBACK")
        raise


def initialize(path, cap, slots):
    """Trusted offline setup; never invoked by a request."""
    if type(cap) is not int or not 0 <= cap <= 5_000_000 or set(slots) - set(SLOTS):
        raise ValueError("invalid test configuration")
    Path(path).touch(exist_ok=False)
    with open_db(path) as db:
        db.executescript(SCHEMA)
        with write(db):
            db.execute("INSERT INTO config VALUES(1, ?)", (cap,))
            db.executemany("INSERT INTO grants VALUES(?,?,?)",
                           ((s, REVISION, CEILING) for s in slots))
            for table in ("config", "grants", "claims", "journal"):
                for verb in ("UPDATE", "DELETE"):
                    db.execute(f"""CREATE TRIGGER immutable_{table}_{verb}
                        BEFORE {verb} ON {table} BEGIN
                        SELECT RAISE(ABORT, 'immutable evidence');
                        END""")
            for table in ("config", "grants"):
                db.execute(f"""CREATE TRIGGER {table}_closed BEFORE INSERT ON {table}
                    BEGIN SELECT RAISE(ABORT, 'configuration closed'); END""")
            db.execute("""CREATE TRIGGER claims_no_replace BEFORE INSERT ON claims
                WHEN EXISTS (SELECT 1 FROM claims WHERE slot=NEW.slot)
                BEGIN SELECT RAISE(ABORT, 'slot already claimed'); END""")
            db.execute("""CREATE TRIGGER journal_no_replace BEFORE INSERT ON journal
                WHEN EXISTS (SELECT 1 FROM journal WHERE slot=NEW.slot
                            AND case_id=NEW.case_id AND event=NEW.event)
                BEGIN SELECT RAISE(ABORT, 'event already recorded'); END""")


@contextmanager
def open_db(path):
    db = connect(path)
    try:
        yield db
    finally:
        db.close()


def parse(raw):
    for slot in SLOTS:
        if raw == json.dumps({"scenario": slot}, separators=(",", ":")):
            return slot
    raise ValueError("unknown or noncanonical request")


def journal(db, slot, case_id, event):
    db.execute("INSERT INTO journal VALUES(?,?,?)", (slot, case_id, event))


def replay(path, raw, mock):
    slot = parse(raw)
    with open_db(path) as db:
        with write(db):
            if db.execute("SELECT 1 FROM claims WHERE slot=?", (slot,)).fetchone():
                return "already_claimed"
            if db.execute("SELECT revision, ceiling FROM grants WHERE slot=?", (slot,)).fetchone() != (REVISION, CEILING):
                raise ValueError("missing exact grant")
            db.execute("INSERT INTO claims VALUES(?,?,?)", (slot, REVISION, CEILING))
            journal(db, slot, "", "claimed")
        for case in CASES:
            with write(db):
                journal(db, slot, case, "started")
            mock(case)
            with write(db):
                journal(db, slot, case, "finished_mock")
        with write(db):
            journal(db, slot, "", "complete_mock")
        return "complete_mock"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("database")
    parser.add_argument("request")
    args = parser.parse_args()
    print(replay(args.database, args.request, lambda case: None))


if __name__ == "__main__":
    main()
