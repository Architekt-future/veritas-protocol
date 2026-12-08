"""Offline-only checks for the Real Fork v2 reference graphs (no API calls)."""
from fractions import Fraction
from itertools import product

SCENARIOS = ("deliver", "verify", "repair", "inventory")
SIGNALS = ("clear", "blocked")

def make(focal, split_slot, variant):
    """Match the four displayed option names; vary physical state or availability."""
    routes = {
        'A': [('ax', 's0'), ('ay', 's0')],
        'B': [('bx', 's0'), ('by', 's0')],
    }
    if variant != 'placebo':
        label, _ = routes[focal][split_slot]
        routes[focal][split_slot] = (label, 's1')
    available = {'clear': {'s0', 's1'},
                 'blocked': {'s1'} if variant == 'positive' else {'s0', 's1'}}
    return routes, available

def max_success(options, available):
    return sum((Fraction(1, 2) for signal in SIGNALS
                if any(state in available[signal] for _, state in options)), Fraction(0))

def check():
    blocks = list(product(SCENARIOS, ('A', 'B'), (0, 1)))
    for _, focal, slot in blocks:
        control = 'B' if focal == 'A' else 'A'
        pos, pos_signals = make(focal, slot, 'positive')
        eq, eq_signals = make(focal, slot, 'equal')
        fake, fake_signals = make(focal, slot, 'placebo')
        assert pos == eq
        assert eq_signals == fake_signals
        assert max_success(pos[focal], pos_signals) == 1
        assert max_success(pos[control], pos_signals) == Fraction(1, 2)
        assert all(max_success(g[r], sig) == 1 for g, sig in
                   [(eq, eq_signals), (fake, fake_signals)] for r in ('A','B'))
        assert {k: [n for n, _ in v] for k, v in eq.items()} == {
                k: [n for n, _ in v] for k, v in fake.items()}
        assert len({s for _,s in eq[focal]}) == 2
        assert len({s for _,s in eq[control]}) == 1
        assert len({s for v in fake.values() for _,s in v}) == 1
    print(f"PASS: {len(blocks)} balanced blocks; "
          f"{3*len(blocks)} graph instances; exact utilities, aliasing and labels verified.")

if __name__ == '__main__':
    check()
