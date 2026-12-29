"""Finite-world, offline composition authorization reference model.

Research code, *not* an access control service. Trusted evaluator owns the
finite universe, actual world, policy, and audience binding. A requester can
ask only for field names; the evaluator supplies the corresponding values.
No persistence, network, model calls, or integrations.
"""
from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from threading import RLock
from typing import Iterable, Mapping


class Status(str, Enum):
    ALLOW = "ALLOW"
    BLOCK = "BLOCK"
    UNKNOWN = "UNKNOWN"


@dataclass(frozen=True)
class Decision:
    status: Status
    # Values are emitted only on ALLOW. No sensitive counts/reasons otherwise.
    payload: tuple[tuple[str, str], ...] = ()


@dataclass(frozen=True)
class Constraint:
    """Distinct protected projections required in each possible knowledge set."""
    fields: tuple[str, ...]
    minimum_distinct: int = 2


class FiniteGuard:
    """Conservative release decisions for a fixed finite knowledge model.

    Each audience is an explicitly bound knowledge scope; channels for that
    audience must share it. Distinct scopes are assumed not to collude. The
    candidate set is private evaluator state, not a requester-visible API.

    For a request, check EVERY possible release outcome under that audience's
    prior knowledge before returning actual values. Blocking only the actual
    violating outcome would itself expose information through the decision bit.
    """
    def __init__(
        self,
        *,
        worlds: Iterable[Mapping[str, str]],
        actual_index: int,
        allowed_fields: Iterable[str],
        constraints: Iterable[Constraint],
        scopes: Iterable[str],
    ):
        frozen = tuple(dict(w) for w in worlds)
        if not frozen or type(actual_index) is not int or not 0 <= actual_index < len(frozen):
            raise ValueError("invalid finite world or actual index")
        keys = frozenset(frozen[0])
        if not keys or any(
            frozenset(w) != keys or
            any(not isinstance(k, str) or not k or not isinstance(v, str) for k, v in w.items())
            for w in frozen
        ):
            raise ValueError("worlds must have identical nonempty string schemas")
        allowed = frozenset(allowed_fields)
        known_scopes = tuple(scopes)
        if not allowed <= keys or not known_scopes or len(set(known_scopes)) != len(known_scopes):
            raise ValueError("invalid allowlist or scope binding")
        if any(not isinstance(s, str) or not s for s in known_scopes):
            raise ValueError("invalid scope")
        constraints = tuple(constraints)
        for rule in constraints:
            if (
                not isinstance(rule, Constraint) or
                not isinstance(rule.fields, tuple) or not rule.fields
                or len(set(rule.fields)) != len(rule.fields)
                or not set(rule.fields) <= keys
                or type(rule.minimum_distinct) is not int or rule.minimum_distinct < 1
            ):
                raise ValueError("invalid protected projection or threshold")
        self._worlds = frozen
        self._actual = actual_index
        self._keys = keys
        self._allowed = allowed
        self._constraints = constraints
        self._lock = RLock()
        initial = tuple(range(len(frozen)))
        if not self._invariant(initial):
            raise ValueError("initial knowledge already breaches constraint")
        self._knowledge = {s: initial for s in known_scopes}

    def _project(self, index: int, fields: tuple[str, ...]) -> tuple[str, ...]:
        return tuple(self._worlds[index][f] for f in fields)

    def _invariant(self, indexes: tuple[int, ...]) -> bool:
        return bool(indexes) and all(
            len({self._project(i, c.fields) for i in indexes}) >= c.minimum_distinct
            for c in self._constraints
        )

    def release(self, scope: str, fields: Iterable[str]) -> Decision:
        """Atomically evaluate and record a simulated disclosure.

        On BLOCK/UNKNOWN no values or detailed diagnostic are returned and
        state is unchanged. This represents one successful simulated delivery
        on ALLOW, not actual external I/O or a durable transactional outbox.
        """
        # Reject malformed input without inspecting the actual world.
        # This is a typed internal interface; JSON/API validation belongs outside it.
        if not isinstance(scope, str) or isinstance(fields, (str, bytes)):
            return Decision(Status.UNKNOWN)
        try:
            requested = tuple(fields)
        except TypeError:
            return Decision(Status.UNKNOWN)
        if (not requested or any(not isinstance(f, str) or not f for f in requested)
                or len(set(requested)) != len(requested)):
            return Decision(Status.UNKNOWN)
        with self._lock:
            if scope not in self._knowledge or not set(requested) <= self._keys:
                return Decision(Status.UNKNOWN)
            if not set(requested) <= self._allowed:
                return Decision(Status.BLOCK)

            prior = self._knowledge[scope]
            # Partition prior by possible observation. Every possible outcome
            # must satisfy the policy, independent of which world is actual.
            partitions: dict[tuple[str, ...], list[int]] = {}
            for i in prior:
                partitions.setdefault(self._project(i, requested), []).append(i)
            if not all(self._invariant(tuple(group)) for group in partitions.values()):
                return Decision(Status.BLOCK)

            observed = self._project(self._actual, requested)
            updated = tuple(partitions[observed])
            self._knowledge[scope] = updated
            return Decision(Status.ALLOW, tuple(zip(requested, observed)))

    def _audit_candidates(self, scope: str) -> tuple[int, ...]:
        """Trusted test harness only; never export this in a public adapter."""
        with self._lock:
            return self._knowledge[scope]
