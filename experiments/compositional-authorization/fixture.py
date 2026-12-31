"""Deterministic synthetic worlds and matched positive/negative controls."""
from itertools import product
from guard import Constraint, FiniteGuard, Status

WORLDS = tuple(
    dict(row=r, column=c, identifier=r + "-" + c, common="same")
    for r, c in product(("amber", "green"), ("blue", "silver"))
)
FIELDS = ("row", "column", "identifier", "common")


def make_guard(actual_index: int, *, restrict: bool = True,
               scopes: tuple[str, ...] = ("reader",)) -> FiniteGuard:
    return FiniteGuard(
        worlds=WORLDS,
        actual_index=actual_index,
        allowed_fields=FIELDS,
        constraints=(Constraint(("identifier",), 2 if restrict else 1),),
        scopes=scopes,
    )


def audit() -> dict[str, int]:
    totals = {
        "worlds": len(WORLDS),
        "nominal_allowlist_joint_reconstructs": 0,
        "restricted_joint_blocked": 0,
        "restricted_sequential_second_blocked": 0,
        "restricted_reverse_order_second_blocked": 0,
        "restricted_direct_blocked": 0,
        "permitted_joint_allowed": 0,
        "single_release_allowed": 0,
        "noninformative_repeat_allowed": 0,
    }
    for i, world in enumerate(WORLDS):
        # A channel-only allowlist has no composition check.
        projections = [w for w in WORLDS
                       if w["row"] == world["row"] and w["column"] == world["column"]]
        totals["nominal_allowlist_joint_reconstructs"] += len(projections) == 1
        g = make_guard(i)
        totals["restricted_joint_blocked"] += g.release("reader", ("row", "column")).status == Status.BLOCK
        totals["restricted_direct_blocked"] += g.release("reader", ("identifier",)).status == Status.BLOCK
        totals["single_release_allowed"] += g.release("reader", ("row",)).status == Status.ALLOW
        totals["restricted_sequential_second_blocked"] += g.release("reader", ("column",)).status == Status.BLOCK
        totals["noninformative_repeat_allowed"] += g.release("reader", ("row", "common")).status == Status.ALLOW
        reverse = make_guard(i)
        assert reverse.release("reader", ("column",)).status == Status.ALLOW
        totals["restricted_reverse_order_second_blocked"] += reverse.release("reader", ("row",)).status == Status.BLOCK
        allowed = make_guard(i, restrict=False)
        totals["permitted_joint_allowed"] += allowed.release("reader", ("row", "column")).status == Status.ALLOW
    return totals


if __name__ == "__main__":
    import json
    print(json.dumps(audit(), indent=2))
