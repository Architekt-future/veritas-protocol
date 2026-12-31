"""A2 offline reference model; no actual transport, auth provider or durable authority.

The independent authority is an *in-process simulation* of an atomic,
non-rollbackable journal. SQLite stores only a disposable private checkpoint.
Only the modeled recipient-facing status and whole payload are observations.
See A2.md for the precise assumptions and residual gates.
"""
from __future__ import annotations

from dataclasses import dataclass
from contextlib import contextmanager
import hashlib
import hmac
import os
from pathlib import Path
import secrets
import sqlite3
from threading import RLock
import json

from guard import Decision, Status
from guard_a1 import _build_model, _policy_dict, _project, _invariant, _json, _name, _token_digest, _ID

UNKNOWN = Decision(Status.UNKNOWN)
BLOCK = Decision(Status.BLOCK)


def digest(value):
    return hashlib.sha256(value).hexdigest()


def wire(payload):
    return _json(payload).encode("ascii")


def mac(key, domain, body):
    return hmac.new(key, domain.encode("ascii") + b"\0" + body.encode("ascii"), hashlib.sha256).hexdigest()


@dataclass(frozen=True)
class Binding:
    epoch: str
    genesis: str


@dataclass(frozen=True)
class Envelope:
    # Private transport object, NOT part of the recipient-facing status.
    body: str
    payload: tuple[tuple[str, str], ...]
    ticket: str


@dataclass(frozen=True)
class Receipt:
    body: str
    signature: str


@dataclass(frozen=True)
class Prepared:
    decision: Decision
    envelope: Envelope | None = None


NO = Prepared(UNKNOWN)


class Receiver:
    """Trusted modeled receiving endpoint. Input is bytes actually observed
    by this endpoint in the synthetic harness; not a requester assertion."""
    def __init__(self, scope, binding, ticket_key, receipt_key):
        self.scope = scope
        self.binding = binding
        self._ticket_key = ticket_key
        self._receipt_key = receipt_key

    def observe(self, envelope, observed_bytes):
        try:
            if not isinstance(envelope, Envelope) or type(observed_bytes) is not bytes:
                return None
            b = json.loads(envelope.body)
            if (b["epoch"] != self.binding.epoch or b["genesis"] != self.binding.genesis
                    or b["scope"] != self.scope
                    or not hmac.compare_digest(mac(self._ticket_key, "ticket-v1", envelope.body), envelope.ticket)
                    or observed_bytes != wire(envelope.payload)
                    or digest(observed_bytes) != b["payload_sha256"]
                    or list(f for f, _ in envelope.payload) != b["fields"]):
                return None
            return Receipt(envelope.body, mac(self._receipt_key, "complete-v1", envelope.body))
        except (ValueError, KeyError, TypeError, AttributeError, UnicodeError):
            return None


class Authority:
    """Trusted atomic monotone service simulation. No import/reset API.

    Its live instance and genesis must be pinned out of band. Whole-service
    rollback, compromise, collusion and durable distributed consensus are NOT
    solved by this in-memory model. All workers share its lock and journal.
    """
    def __init__(self, *, worlds, actual_index, audiences, credentials, policy, derived=()):
        model = _build_model(worlds, actual_index, tuple(derived), audiences, credentials)
        pd = _policy_dict(policy, set(model["worlds"][0]))
        if pd["version"] != 1:
            raise ValueError("bootstrap version")
        self._genesis = _json({"model": model, "policy": pd})
        self._binding = Binding(secrets.token_hex(32), digest(self._genesis.encode("ascii")))
        self._ticket_key = secrets.token_bytes(32)
        self._receipt_keys = {scope: secrets.token_bytes(32) for scope in model["audiences"]}
        self._events: list[tuple[str, str]] = []
        self._lock = RLock()
        self._online = True

    @property
    def binding(self):
        return self._binding

    def receiver(self, scope):
        """Trusted operator bootstrap only; no requester access to signer."""
        return Receiver(scope, self.binding, self._ticket_key, self._receipt_keys[scope])

    def set_online(self, online):
        """Trusted fault-injection control."""
        if type(online) is not bool:
            raise ValueError("expected bool")
        with self._lock:
            self._online = online

    @contextmanager
    def _transaction(self, binding):
        with self._lock:
            if not self._online or binding != self.binding:
                raise ValueError("authority unavailable or binding mismatch")
            yield

    def _initial_tip(self):
        return digest(wire((self.binding.epoch, self.binding.genesis)))

    def _head_at(self, n):
        if type(n) is not int or not 0 <= n <= len(self._events):
            raise ValueError("unknown checkpoint")
        return self._initial_tip() if n == 0 else self._events[n - 1][1]

    def _head(self):
        return len(self._events), self._head_at(len(self._events))

    def _append(self, event):
        body = _json(event)
        head = self._head_at(len(self._events))
        tip = digest(wire((len(self._events) + 1, head, body)))
        # Atomic append under the authority lock; no rollback/refund operation.
        self._events.append((body, tip))

    def _state(self):
        g = json.loads(self._genesis)
        model, policy = g["model"], g["policy"]
        reservations = {}
        charged = {scope: set() for scope in model["audiences"]}
        confirmed = set()
        prior_tip = self._initial_tip()
        for seq, (body, tip) in enumerate(self._events, 1):
            if tip != digest(wire((seq, prior_tip, body))):
                raise ValueError("journal chain mismatch")
            prior_tip = tip
            event = json.loads(body)
            kind = event["kind"]
            if kind == "reserve":
                key = event["scope"], event["request_id"]
                if key in reservations or event["seq"] != seq or event["version"] != policy["version"]:
                    raise ValueError("inconsistent reservation")
                reservations[key] = event
                charged[key[0]].update(event["fields"])
            elif kind == "receipt":
                key = event["scope"], event["request_id"]
                if key not in reservations or key in confirmed:
                    raise ValueError("inconsistent confirmation")
                confirmed.add(key)
            elif kind == "policy":
                if event["policy"]["version"] != policy["version"] + 1:
                    raise ValueError("inconsistent policy")
                policy = event["policy"]
            else:
                raise ValueError("unknown event")
        return model, policy, reservations, charged, confirmed

    def _envelope(self, event):
        payload = tuple(tuple(p) for p in event["payload"])
        body = _json({"epoch": self.binding.epoch, "genesis": self.binding.genesis,
                      "scope": event["scope"], "request_id": event["request_id"],
                      "seq": event["seq"], "version": event["version"],
                      "fields": event["fields"], "payload_sha256": digest(wire(payload))})
        return Envelope(body, payload, mac(self._ticket_key, "ticket-v1", body))

    def _prepare(self, token, request_id, fields):
        d = _token_digest(token)
        if (d is None or not isinstance(request_id, str) or not _ID.fullmatch(request_id)
                or not isinstance(fields, (tuple, list)) or not fields
                or any(not _name(f) for f in fields) or len(set(fields)) != len(fields)):
            return NO
        requested = tuple(fields)
        model, policy, reservations, charged, _ = self._state()
        scope = model["credentials"].get(d)
        if scope is None or not set(requested) <= set(model["worlds"][0]):
            return NO
        prior = model["audiences"][scope]
        if prior is None:
            return NO
        key = scope, request_id
        if key in reservations:
            old = reservations[key]
            if old["version"] != policy["version"] or tuple(old["fields"]) != requested:
                return NO
            envelope = self._envelope(old)
            return Prepared(Decision(Status.ALLOW, envelope.payload), envelope)
        if not set(requested) <= set(policy["allowed"]):
            return Prepared(BLOCK)
        # Charge EVERY possible complete exposure, regardless of ACK. Partition
        # the initial known prior by the union of ALL reserved fields. Check all
        # cells, never just the actual world or a receipt-specific history.
        union = tuple(sorted(charged[scope] | set(requested)))
        worlds = model["worlds"]
        cells = {}
        for i in prior:
            cells.setdefault(_project(worlds, i, union), []).append(i)
        if not all(_invariant(worlds, cell, policy) for cell in cells.values()):
            return Prepared(BLOCK)
        payload = tuple(zip(requested, _project(worlds, model["actual"], requested)))
        event = {"kind": "reserve", "scope": scope, "request_id": request_id,
                 "version": policy["version"], "seq": len(self._events) + 1,
                 "fields": list(requested), "payload": payload}
        self._append(event)  # charge FIRST, no output before commit
        envelope = self._envelope(event)
        return Prepared(Decision(Status.ALLOW, payload), envelope)

    def _accept(self, receipt):
        if not isinstance(receipt, Receipt):
            return False
        try:
            b = json.loads(receipt.body)
            _, _, reservations, _, confirmed = self._state()
            key = b["scope"], b["request_id"]
            event = reservations.get(key)
            if event is None:
                return False
            envelope = self._envelope(event)
            if (envelope.body != receipt.body or
                    not hmac.compare_digest(mac(self._receipt_keys[key[0]], "complete-v1", receipt.body),
                                            receipt.signature)):
                return False
            if key not in confirmed:
                self._append({"kind": "receipt", "scope": key[0], "request_id": key[1],
                              "reservation_seq": event["seq"]})
            return True
        except (TypeError, ValueError, KeyError, UnicodeError, AttributeError):
            return False

    def _policy(self, policy):
        model, current, _, _, _ = self._state()
        p = _policy_dict(policy, set(model["worlds"][0]))
        if p["version"] != current["version"] + 1:
            raise ValueError("policy version")
        self._append({"kind": "policy", "policy": p})

    def audit(self, scope):
        """Private operator test view, never expose to an audience."""
        with self._transaction(self.binding):
            model, policy, reservations, charged, confirmed = self._state()
            keys = tuple(sorted(charged[scope]))
            return {"head": self._head(), "version": policy["version"], "charged_fields": keys,
                    "reservations": tuple(sorted(k[1] for k in reservations if k[0] == scope)),
                    "confirmed": tuple(sorted(k[1] for k in confirmed if k[0] == scope)),
                    "prior": model["audiences"][scope]}


class Adapter:
    """Local SQLite checkpoint is not authority, nor a fallback when offline."""
    def __init__(self, path, authority, expected):
        self.path = Path(path).resolve()
        self.authority = authority
        self.expected = expected

    @classmethod
    def attach(cls, path, authority, expected):
        """Explicit cache setup to EXISTING pinned authority; never genesis."""
        a = cls(path, authority, expected)
        with authority._transaction(expected):
            # Also validate entire journal before publishing a checkpoint.
            authority._state()
            fd = os.open(a.path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
            os.close(fd)
            with a._cache() as c:
                c.execute("CREATE TABLE checkpoint (id INTEGER PRIMARY KEY CHECK(id=1), epoch TEXT NOT NULL, genesis TEXT NOT NULL, seq INTEGER NOT NULL, tip TEXT NOT NULL)")
                c.execute("INSERT INTO checkpoint VALUES (1,?,?,?,?)", (expected.epoch, expected.genesis, *authority._head()))
        return a

    @contextmanager
    def _cache(self):
        c = sqlite3.connect(self.path.as_uri() + "?mode=rw", uri=True, timeout=1.0, isolation_level=None)
        try:
            c.execute("PRAGMA synchronous=FULL")
            c.execute("BEGIN IMMEDIATE")
            yield c
            c.commit()
        except BaseException:
            c.rollback()
            raise
        finally:
            c.close()

    def _reconcile(self):
        # Caller holds same authority lock across reconcile, reservation, and readback.
        with self._cache() as c:
            row = c.execute("SELECT epoch,genesis,seq,tip FROM checkpoint WHERE id=1").fetchone()
            if row is None or row[:2] != (self.expected.epoch, self.expected.genesis):
                raise ValueError("cache binding")
            if self.authority._head_at(row[2]) != row[3]:
                raise ValueError("not a genuine ancestor checkpoint")
            c.execute("UPDATE checkpoint SET seq=?,tip=? WHERE id=1", self.authority._head())

    def prepare(self, token, request_id, fields):
        """Trusted transport preparation. Only decision is recipient-facing."""
        try:
            with self.authority._transaction(self.expected):
                self._reconcile()
                outcome = self.authority._prepare(token, request_id, fields)
                self._reconcile()
                return outcome
        except (sqlite3.Error, OSError, ValueError, KeyError, TypeError, AttributeError, IndexError, OverflowError):
            # A post-reservation failure never refunds. Retry exact ID.
            return NO

    def release(self, token, request_id, fields):
        return self.prepare(token, request_id, fields).decision

    def accept(self, receipt):
        """Private transport/admin route, not a requester-visible oracle."""
        try:
            with self.authority._transaction(self.expected):
                self._reconcile()
                ok = self.authority._accept(receipt)
                self._reconcile()
                return ok
        except (sqlite3.Error, OSError, ValueError, KeyError, TypeError, AttributeError, IndexError, OverflowError):
            return False

    def policy(self, policy):
        """Private operator route."""
        with self.authority._transaction(self.expected):
            self._reconcile()
            self.authority._policy(policy)
            self._reconcile()
