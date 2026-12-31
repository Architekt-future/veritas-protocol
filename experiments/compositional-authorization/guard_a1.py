"""Synthetic, durable compositional-authorization reference model (A1).

Offline lab only. No network, actual user data, or production adapter. The
operator, finite world model, SQLite file, and complete-delivery attestations
are trusted. See A1.md for the precise security/availability contract.
"""
from __future__ import annotations

from contextlib import contextmanager
from dataclasses import dataclass
import hashlib
import json
import os
from pathlib import Path
import re
import sqlite3
from typing import Iterable, Mapping

from guard import Constraint, Decision, Status


@dataclass(frozen=True)
class Derived:
    """Trusted, total finite lookup; never a requester-provided expression."""
    name: str
    fields: tuple[str, ...]
    table: Mapping[tuple[str, ...], str]


@dataclass(frozen=True)
class Policy:
    version: int
    allowed_fields: tuple[str, ...]
    constraints: tuple[Constraint, ...]


_SCHEMA = 1
_ID = re.compile(r"[A-Za-z0-9._:-]{1,128}\Z")
_UNKNOWN = Decision(Status.UNKNOWN)
_BLOCK = Decision(Status.BLOCK)


def _json(value):
    return json.dumps(value, ensure_ascii=True, sort_keys=True, separators=(",", ":"))


def _name(value):
    return isinstance(value, str) and bool(value) and len(value) <= 128


def _token_digest(token):
    if not isinstance(token, str) or not 16 <= len(token) <= 256:
        return None
    try:
        return hashlib.sha256(token.encode("utf-8")).hexdigest()
    except UnicodeError:
        return None


def _policy_dict(policy: Policy, keys: set[str]):
    if not isinstance(policy, Policy) or type(policy.version) is not int or policy.version < 1:
        raise ValueError("bad policy version")
    allowed = policy.allowed_fields
    rules = policy.constraints
    if (not isinstance(allowed, tuple) or any(not _name(f) for f in allowed)
            or len(set(allowed)) != len(allowed) or not set(allowed) <= keys
            or not isinstance(rules, tuple)):
        raise ValueError("bad policy fields")
    result = []
    for r in rules:
        if (not isinstance(r, Constraint) or not isinstance(r.fields, tuple) or not r.fields
                or any(not _name(f) for f in r.fields) or len(set(r.fields)) != len(r.fields)
                or not set(r.fields) <= keys or type(r.minimum_distinct) is not int
                or r.minimum_distinct < 1):
            raise ValueError("bad constraint")
        result.append({"fields": list(r.fields), "minimum": r.minimum_distinct})
    return {"version": policy.version, "allowed": list(allowed), "constraints": result}


def _build_model(worlds, actual_index, derived, audiences, credentials):
    copies = tuple(dict(w) for w in worlds)
    if not copies or type(actual_index) is not int or not 0 <= actual_index < len(copies):
        raise ValueError("bad actual index or empty universe")
    keys = set(copies[0])
    if not keys or any(set(w) != keys or any(not _name(k) or not isinstance(v, str)
                                            for k, v in w.items()) for w in copies):
        raise ValueError("worlds need identical nonempty string schemas")
    base_keys = set(keys)
    for d in derived:
        if (not isinstance(d, Derived) or not _name(d.name) or d.name in keys
                or not isinstance(d.fields, tuple) or not d.fields
                or any(not _name(f) for f in d.fields) or len(set(d.fields)) != len(d.fields)
                or not set(d.fields) <= base_keys):
            raise ValueError("bad derived projection")
        observed = {tuple(w[f] for f in d.fields) for w in copies}
        if set(d.table) != observed or any(not isinstance(v, str) for v in d.table.values()):
            raise ValueError("derived lookup must be total on modeled worlds")
        for w in copies:
            w[d.name] = d.table[tuple(w[f] for f in d.fields)]
        keys.add(d.name)
    if not audiences or not credentials:
        raise ValueError("explicit audience and credential bindings required")
    priors = {}
    for scope, prior in audiences.items():
        if not _name(scope):
            raise ValueError("bad audience binding")
        if prior is None:  # epistemically unknown, NOT 'all worlds'
            priors[scope] = None
            continue
        if (not isinstance(prior, tuple) or any(type(i) is not int for i in prior)
                or len(set(prior)) != len(prior) or actual_index not in prior
                or any(not 0 <= i < len(copies) for i in prior)):
            raise ValueError("bad known prior")
        priors[scope] = sorted(prior)
    digests = {}
    for token, scope in credentials.items():
        digest = _token_digest(token)
        if digest is None or not _name(scope) or scope not in priors or digest in digests:
            raise ValueError("bad credential binding")
        digests[digest] = scope
    if set(digests.values()) != set(priors):
        raise ValueError("every modeled audience needs a credential binding")
    return {"worlds": list(copies), "actual": actual_index, "audiences": priors,
            "credentials": digests, "schema": _SCHEMA}


def _project(worlds, i, fields):
    return tuple(worlds[i][f] for f in fields)


def _invariant(worlds, candidates, policy):
    return bool(candidates) and all(
        len({_project(worlds, i, rule["fields"]) for i in candidates}) >= rule["minimum"]
        for rule in policy["constraints"]
    )


class DurableGuard:
    """All workers use ONE trusted, local SQLite file. No public admin API.

    `release` is the only modeled recipient-facing operation. Every ALLOW is
    committed as a reservation before a payload is returned to the caller.
    Returning to a trusted caller is not proof of external delivery. Pending
    reservations freeze unrelated releases in that audience until a trusted
    complete-delivery attestation. No negative acknowledgement rolls back
    knowledge; a missing/rolled-back database is not a fresh audience.
    """

    def __init__(self, path):
        self.path = Path(path).resolve()

    @classmethod
    def create(cls, path, *, worlds: Iterable[Mapping[str, str]], actual_index: int,
               derived: Iterable[Derived] = (),
               audiences: Mapping[str, tuple[int, ...] | None],
               credentials: Mapping[str, str], policy: Policy):
        """Explicit, exclusive one-time bootstrap: never implicitly recreate."""
        model = _build_model(worlds, actual_index, tuple(derived), audiences, credentials)
        pd = _policy_dict(policy, set(model["worlds"][0]))
        if pd["version"] != 1:
            raise ValueError("bootstrap policy must be version 1")
        g = cls(path)
        fd = os.open(g.path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
        os.close(fd)
        # If bootstrap fails the incomplete DB remains, and open/release fail
        # closed. It is not safe to silently reset a production history.
        with g._tx() as c:
            for sql in (
                "CREATE TABLE meta (id INTEGER PRIMARY KEY CHECK(id=1), model TEXT NOT NULL, version INTEGER NOT NULL)",
                "CREATE TABLE policy (version INTEGER PRIMARY KEY, body TEXT NOT NULL)",
                "CREATE TABLE audience (scope TEXT PRIMARY KEY, candidates TEXT, pending TEXT)",
                "CREATE TABLE reservation (scope TEXT NOT NULL, request_id TEXT NOT NULL, version INTEGER NOT NULL, fields TEXT NOT NULL, payload TEXT NOT NULL, delivery TEXT NOT NULL CHECK(delivery IN ('PENDING','UNCERTAIN','CONFIRMED')), PRIMARY KEY(scope,request_id), FOREIGN KEY(scope) REFERENCES audience(scope), FOREIGN KEY(version) REFERENCES policy(version))",
            ):
                c.execute(sql)
            c.execute("INSERT INTO policy VALUES (?,?)", (1, _json(pd)))
            c.execute("INSERT INTO meta VALUES (1,?,1)", (_json(model),))
            c.executemany("INSERT INTO audience VALUES (?,?,NULL)",
                          [(a, None if k is None else _json(k)) for a, k in model["audiences"].items()])
        return cls.open(path)

    @classmethod
    def open(cls, path):
        g = cls(path)
        with g._tx() as c:
            g._state(c)  # missing/incomplete DB is an error, never a bootstrap
            c.execute("SELECT scope,candidates,pending FROM audience LIMIT 1").fetchall()
            c.execute("SELECT scope,request_id,delivery FROM reservation LIMIT 1").fetchall()
        return g

    @contextmanager
    def _tx(self):
        c = sqlite3.connect(self.path.as_uri() + "?mode=rw", uri=True, timeout=2.0,
                            isolation_level=None)
        try:
            c.execute("PRAGMA foreign_keys=ON")
            c.execute("PRAGMA synchronous=FULL")
            c.execute("BEGIN IMMEDIATE")
            yield c
            c.commit()
        except BaseException:
            c.rollback()
            raise
        finally:
            c.close()

    @staticmethod
    def _state(c):
        row = c.execute("SELECT model,version FROM meta WHERE id=1").fetchone()
        if row is None:
            raise ValueError("uninitialized model")
        model = json.loads(row[0])
        if model["schema"] != _SCHEMA:
            raise ValueError("unknown schema")
        rowp = c.execute("SELECT body FROM policy WHERE version=?", (row[1],)).fetchone()
        if rowp is None:
            raise ValueError("missing policy")
        policy = json.loads(rowp[0])
        if policy["version"] != row[1]:
            raise ValueError("inconsistent policy")
        return model, policy

    def release(self, token: str, request_id: str, fields) -> Decision:
        """Recipient-facing: generic errors, no payload on BLOCK/UNKNOWN.

        Only authenticated token -> audience binding; no argument to select a
        scope. An ALLOW for an existing ID is the same payload, under the same
        policy version, and only if it cannot pass a different pending ID.
        """
        digest = _token_digest(token)
        if (digest is None or not isinstance(request_id, str) or not _ID.fullmatch(request_id)
                or not isinstance(fields, (tuple, list)) or not fields
                or any(not _name(f) for f in fields) or len(set(fields)) != len(fields)):
            return _UNKNOWN
        requested = tuple(fields)
        try:
            with self._tx() as c:
                model, policy = self._state(c)
                scope = model["credentials"].get(digest)
                if scope is None or not set(requested) <= set(model["worlds"][0]):
                    return _UNKNOWN
                prior_json, pending = c.execute(
                    "SELECT candidates,pending FROM audience WHERE scope=?", (scope,)).fetchone()
                if prior_json is None:  # known unknown: never grant on a guessed prior
                    return _UNKNOWN
                if pending is not None and pending != request_id:
                    return _UNKNOWN  # status independent of any undelivered values
                old = c.execute("SELECT version,fields,payload,delivery FROM reservation WHERE scope=? AND request_id=?",
                                (scope, request_id)).fetchone()
                if old is not None:
                    if (old[0] != policy["version"] or tuple(json.loads(old[1])) != requested
                            or (pending == request_id) != (old[3] != "CONFIRMED")):
                        return _UNKNOWN
                    return Decision(Status.ALLOW, tuple(tuple(p) for p in json.loads(old[2])))
                if pending is not None:  # inconsistent state; no repair by reset
                    return _UNKNOWN
                if not set(requested) <= set(policy["allowed"]):
                    return _BLOCK
                prior = json.loads(prior_json)
                worlds = model["worlds"]
                actual = model["actual"]
                if (not isinstance(prior, list) or type(actual) is not int
                        or any(type(i) is not int or not 0 <= i < len(worlds) for i in prior)
                        or len(set(prior)) != len(prior) or actual not in prior):
                    return _UNKNOWN
                partitions = {}
                for i in prior:
                    partitions.setdefault(_project(worlds, i, requested), []).append(i)
                if not _invariant(worlds, prior, policy) or not all(
                        _invariant(worlds, group, policy) for group in partitions.values()):
                    return _BLOCK
                observed = _project(worlds, actual, requested)
                payload = tuple(zip(requested, observed))
                # Potential disclosure is charged before the caller can see the
                # payload. This commits atomically with the reservation/lock.
                c.execute("INSERT INTO reservation VALUES (?,?,?,?,?, 'PENDING')",
                          (scope, request_id, policy["version"], _json(requested), _json(payload)))
                c.execute("UPDATE audience SET candidates=?,pending=? WHERE scope=?",
                          (_json(partitions[observed]), request_id, scope))
                # Python exits the context manager (commits) BEFORE returning.
                return Decision(Status.ALLOW, payload)
        except (sqlite3.Error, OSError, ValueError, TypeError, KeyError, IndexError,
                AttributeError, OverflowError):
            # Never include SQL errors, data, scope or candidate counts in a
            # modeled recipient-visible failure. No automatic reinitialization.
            return _UNKNOWN

    def _operator_delivery(self, scope: str, request_id: str, *, complete: bool) -> None:
        """Trusted harness ONLY, not callable by the audience or an adapter.

        complete=True requires evidence that the whole payload reached the
        bound audience. A transport ACK alone or recipient self-report is not
        sufficient. complete=False retains the freeze, never rolls back prior.
        """
        if type(complete) is not bool:
            raise ValueError("bad attestation")
        with self._tx() as c:
            self._state(c)
            row = c.execute("SELECT pending FROM audience WHERE scope=?", (scope,)).fetchone()
            old = c.execute("SELECT delivery FROM reservation WHERE scope=? AND request_id=?",
                            (scope, request_id)).fetchone()
            if row is None or old is None:
                raise ValueError("unknown reservation")
            if old[0] == "CONFIRMED" and complete:
                return  # idempotent trusted attestation
            if row[0] != request_id or old[0] == "CONFIRMED":
                raise ValueError("reservation is no longer pending")
            c.execute("UPDATE reservation SET delivery=? WHERE scope=? AND request_id=?",
                      ("CONFIRMED" if complete else "UNCERTAIN", scope, request_id))
            if complete:
                c.execute("UPDATE audience SET pending=NULL WHERE scope=?", (scope,))

    def _operator_policy(self, policy: Policy) -> None:
        """Atomic version transition, no knowledge reset, no cross-version replay.

        A stricter rule may already be violated by past releases; applying it
        cannot erase disclosed information. New releases then fail closed.
        Old outstanding reservations remain frozen; no implied revocation of
        in-flight bytes, and no new delivery of an old payload via release.
        """
        with self._tx() as c:
            model, current = self._state(c)
            pd = _policy_dict(policy, set(model["worlds"][0]))
            if pd["version"] != current["version"] + 1:
                raise ValueError("policy versions must increase by exactly one")
            c.execute("INSERT INTO policy VALUES (?,?)", (pd["version"], _json(pd)))
            c.execute("UPDATE meta SET version=? WHERE id=1", (pd["version"],))

    def _audit(self, scope: str) -> dict:
        """Trusted test inspection only; not a public logging/exposure API."""
        with self._tx() as c:
            model, policy = self._state(c)
            row = c.execute("SELECT candidates,pending FROM audience WHERE scope=?", (scope,)).fetchone()
            if row is None:
                raise ValueError("unknown audience")
            candidates = None if row[0] is None else tuple(json.loads(row[0]))
            reservations = c.execute("SELECT request_id,version,delivery FROM reservation WHERE scope=? ORDER BY rowid",
                                     (scope,)).fetchall()
            versions = tuple(row[0] for row in c.execute("SELECT version FROM policy ORDER BY version"))
            return {"candidates": candidates, "pending": row[1], "reservations": tuple(reservations),
                    "current_version": policy["version"], "versions": versions,
                    "invariant_now": None if candidates is None else _invariant(model["worlds"], candidates, policy)}
