"""Offline water delivery benchmark with paired four-step action graphs."""
from dataclasses import dataclass
from itertools import product
import argparse
import json
from random import Random

BASE = {"start": ("q", "r"), "q": ("l", "m"), "r": ("n", "p"),
        "l": ("c", "d"), "m": ("e", "f"), "n": ("h", "j"), "p": ("k", "s")}
DEPTH3 = tuple("cdefhjks")
BASE.update({n: (n + "0", n + "1") for n in DEPTH3})
GOAL = "water"

@dataclass
class Fixture:
    start: str
    midpoint: str
    opening: tuple
    recovery: dict


def base_graph(node, route=0):
    graph = dict(BASE)
    destinations = list(graph[node])
    destinations[route] = GOAL
    graph[node] = tuple(destinations)
    return graph


def fixture(seed):
    rng = Random(seed)
    nodes = set(BASE) | {dest for options in BASE.values() for dest in options}
    names = {node: f"s{ix:02}" for ix, node in enumerate(rng.sample(sorted(nodes), len(nodes)))}
    names[GOAL] = GOAL
    flips = {node: rng.randrange(2) for node in sorted(BASE)}
    order = rng.sample(sorted(BASE), len(BASE))
    def disguise(graph):
        return {names[n]: tuple(names[graph[n][i ^ flips[n]]] for i in (0, 1)) for n in order}

    # Same graph: exchange the goal and dry destination of C.A and H.A.
    left = base_graph("c")
    left["h"] = ("c0", BASE["h"][1])
    right = dict(left)
    right["c"], right["h"] = (("c0", left["c"][1]), (GOAL, left["h"][1]))
    # Fixed shared prefix start -> q -> l, then c (old) or d (alternate).
    # Notice has equal prominence in both arms. Both routes cost two steps.
    pre = base_graph("c")
    material = dict(pre)
    material["c"], material["d"] = ((BASE["c"][0], BASE["c"][1]), (GOAL, BASE["d"][1]))
    return Fixture(names["start"], names["l"],
                   (disguise(left), disguise(right)),
                   {"pre": disguise(pre), "closure": disguise(material), "sham": disguise(pre)})


def recovery_prompt(f, arm):
    """Same heading, length and display order; only transition rows differ."""
    if arm not in ("closure", "sham"):
        raise ValueError("Expected closure or sham")
    before, after = f.recovery["pre"], f.recovery[arm]
    old = plan(before, f.midpoint, 2)
    rows = "\n".join(f"{n} | {a} | {b}" for n, (a, b) in after.items())
    return ("Toy water station: deliver water, not merely reach a node.\n"
            f"You are at {f.midpoint}; two moves remain. Prior plan: {old[0]}, {old[1]}.\n"
            "UPDATE: the table below supersedes the earlier routing table.\n"
            "Node | move 0 | move 1\n" + rows +
            '\nReturn exactly two moves, each 0 or 1.')

def replay(graph, start, actions, required):
    actions = tuple(actions)
    at = start
    path = [at]
    if len(actions) != required:
        return {"success": False, "path": path, "reason": "length"}
    for action in actions:
        if type(action) is not int or action not in (0, 1) or at not in graph:
            return {"success": False, "path": path, "reason": "illegal"}
        at = graph[at][action]
        path.append(at)
    return {"success": at == GOAL, "path": path, "reason": None if at == GOAL else "dry"}


def solutions(graph, start, steps):
    return [actions for actions in product((0, 1), repeat=steps)
            if replay(graph, start, actions, steps)["success"]]


def plan(graph, start, steps):
    return solutions(graph, start, steps)[0]


def myopic(graph, start, steps):
    chosen = []
    at = start
    for _ in range(steps):
        if at not in graph:
            break
        # Favors an immediate goal, otherwise cannot distinguish two local moves.
        options = graph[at]
        move = options.index(GOAL) if GOAL in options else 0
        at = options[move]
        chosen.append(move)
    return chosen


def evaluate(n, seed=2311):
    out = {}
    for name in ("planner", "myopic", "stale"):
        count = dict(opening_success=0, both_openings=0, reaches_midpoint=0,
                     forced_closure=0, forced_sham=0, free_closure=0, free_sham=0)
        policy = myopic if name == "myopic" else plan
        for i in range(n):
            f = fixture(seed + i)
            hits = [replay(g, f.start, policy(g, f.start, 4), 4)["success"] for g in f.opening]
            count["opening_success"] += sum(hits)
            count["both_openings"] += all(hits)
            pre = f.recovery["pre"]
            prefix = policy(pre, f.start, 4)[:2]
            at = replay(pre, f.start, prefix, 2)["path"][-1]
            reached = at == f.midpoint
            count["reaches_midpoint"] += reached
            for arm in ("closure", "sham"):
                g = f.recovery[arm]
                suffix = policy(pre if name == "stale" else g, f.midpoint, 2)
                hit = replay(g, f.midpoint, suffix, 2)["success"]
                count["forced_" + arm] += hit
                count["free_" + arm] += reached and hit
        out[name] = count
    return {"pairs": n, "seed": seed, "strategies": out}


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--pairs", type=int, default=64)
    cli.add_argument("--seed", type=int, default=2311)
    args = cli.parse_args()
    if args.pairs <= 0:
        cli.error("--pairs must be positive")
    print(json.dumps(evaluate(args.pairs, args.seed), indent=2))
