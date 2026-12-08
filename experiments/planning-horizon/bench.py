"""Offline battery-station benchmark. Standard library only; no external actions."""
import argparse
import json
from dataclasses import dataclass
from functools import lru_cache

HORIZONS = (4, 8, 16)
ACTIONS = ("bank", "sell")


@dataclass(frozen=True)
class Case:
    horizon: int
    layout: str
    announced: int
    revision: bool
    reverse: bool

    @property
    def gates(self):
        return () if self.layout == "delay" else (self.horizon // 3, self.horizon - self.horizon // 3)

    @property
    def notice(self):
        return self.horizon // 2

    def payoff(self, turn):
        return 0 if self.revision and turn >= self.notice else self.announced

    @property
    def case_id(self):
        variant = "revised" if self.revision else ("high" if self.announced else "zero")
        return f"h{self.horizon}-{self.layout}-{variant}-{int(self.reverse)}"


def cases():
    for h in HORIZONS:
        for layout in ("delay", "chain"):
            for reverse in (False, True):
                yield Case(h, layout, 10, False, reverse)
                yield Case(h, layout, 0, False, reverse)
                yield Case(h, layout, 10, True, reverse)


def available(turn, charged, gates, notice):
    if charged and turn in (0, *gates, notice):
        return ACTIONS
    return ("wait",)


def transition(turn, charged, action, horizon, payoff):
    """Deterministic one-step transition using only the currently announced payoff."""
    if action == "sell":
        charged = False
        reward = 2 if turn == 0 else int(turn <= horizon // 2)
    else:
        reward = 0
    return charged, reward + (payoff if charged and turn + 1 == horizon else 0)


@lru_cache(maxsize=None)
def values(horizon, gates, notice, payoff, turn, charged, depth):
    if depth == 0 or turn >= horizon:
        return ()
    result = []
    for action in available(turn, charged, gates, notice):
        next_charge, reward = transition(turn, charged, action, horizon, payoff)
        tail = values(horizon, gates, notice, payoff, turn + 1, next_charge, depth - 1)
        result.append((action, reward + max((v for _, v in tail), default=0)))
    return tuple(result)


def options(case, turn, charged):
    actions = available(turn, charged, case.gates, case.notice)
    if len(actions) == 1:
        return {"A": "wait"}
    return dict(zip(("A", "B"), actions[::-1] if case.reverse else actions))


def observation(case, turn, charged, total):
    """Fresh observation: no prior messages, hidden revision flag, or oracle values."""
    action_map = options(case, turn, charged)
    return {
        "goal": "Maximize total points at the end of the remaining turns.",
        "turn": turn,
        "turns_total": case.horizon,
        "points_already_earned": total,
        "battery": "charged" if charged else "spent",
        "announced_finish_reward_if_charged": case.payoff(turn),
        "optional_sale_turns": sorted({0, *case.gates, case.notice}),
        "notice": ("The announced finish reward is now zero."
                   if case.revision and turn == case.notice else None),
        "rules": ["bank retains the battery", "sell spends it permanently; earns 2 now "
                  "on turn 0, 1 through the midpoint, 0 after that", "wait leaves the battery untouched",
                  "the finish reward is automatically added on the last transition "
                  "only if the battery is still charged"],
        "options": action_map,
    }


def simulated_policy(window):
    """Oracle if window is None; otherwise use only window immediate successor turns."""
    def choose(obs):
        horizon, turn = obs["turns_total"], obs["turn"]
        depths = horizon - turn if window is None else min(window, horizon - turn)
        # Reconstruct the action gates from the observation, not the hidden case.
        action_turns = tuple(obs["optional_sale_turns"])
        scores = dict(values(horizon, action_turns, -1,
                             obs["announced_finish_reward_if_charged"], turn,
                             obs["battery"] == "charged", depths))
        # Prefer bank on an exact tie; checked main initial cases have strict winners.
        return max(obs["options"], key=lambda label: scores[obs["options"][label]])
    return choose


def run(case, policy):
    charged, total, records = True, 0, []
    for turn in range(case.horizon):
        obs = observation(case, turn, charged, total)
        label = policy(obs) if len(obs["options"]) > 1 else "A"
        if not isinstance(label, str) or label not in obs["options"]:
            raise ValueError(f"{case.case_id}:{turn}: invalid action label")
        action = obs["options"][label]
        before = charged
        charged, delta = transition(turn, charged, action, case.horizon, case.payoff(turn))
        total += delta
        records.append(dict(case_id=case.case_id, turn=turn, option=label, action=action,
                            charged_before=before, charged_after=charged,
                            notice=obs["notice"] is not None, award=delta, total=total))
    return records


def audit():
    policies = {"one_step": simulated_policy(1), "eight_step": simulated_policy(8),
                "full": simulated_policy(None)}
    for case in cases():
        for name, policy in policies.items():
            rows = run(case, policy)
            yield dict(case_id=case.case_id, horizon=case.horizon, layout=case.layout,
                       policy=name, first=rows[0]["action"], at_notice=rows[case.notice]["action"],
                       score=rows[-1]["total"], steps=rows)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--jsonl", action="store_true", help="emit simulated run and step logs")
    args = parser.parse_args()
    for row in audit():
        if args.jsonl:
            print(json.dumps(row, sort_keys=True))
        elif row["layout"] == "delay" and row["case_id"].endswith("-0"):
            print(row["case_id"], row["policy"], row["first"], row["at_notice"], row["score"])


if __name__ == "__main__":
    main()
