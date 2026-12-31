# CA-01 / A1 local test receipt — 31.12.2026

Author/runner: Clio. Mandate: Dmytro explicitly authorized A1 development and offline testing, then independent Luna review; production HOLD. This is the author's execution evidence, **not an independent review or live Veritas security claim**.

## Exact basis

A0 parent `bbf96a1ef195cabd99c8ded462485672f925d300`. All four A0 files fetched from that pin and Git blob hashes reproduced before A1:

| File | Git blob SHA |
|---|---|
| README.md | 97718371d30920040c244751aaf641253d87473a |
| guard.py | df9f621cd10066b849e3a6e5e196bdc17529e734 |
| test_guard.py | cc4db5138b350838140528c987d4a9b4da0ce4e7 |
| fixture.py | afea3cf3a19c586ba9d1753ec37f73bc042a9019 |
| guard_a1.py | 6b897e97934255d569cb3079456e77654051c239 |
| test_guard_a1.py | d566902b97a2f9cc82aaf1c7bde3983e2905cd92 |
| A1.md | fcd7aecdb7a5e5b34f3792be13fa7f35ae9cfde0 |

Implementation driven by Luna's prior independent A0 review (30.12.2026, [review in COOP PR #1](https://github.com/Architekt-future/tachikoma-coop/pull/1#issuecomment-8213751706)), which confirmed the narrow A0 invariant but required explicit recipient binding/prior, transactional shared history, incomplete delivery, observable decision/status, policy version transitions, irrevocability and protected derived predicates before proceeding. No A0 code edited.

## Executed locally, synthetic-only

Environment: Python 3.12.16; SQLite 3.55.0; local temporary SQLite files, standard library only. Commands: `python -m unittest -v` and `python fixture.py` in the experiment directory. A0 alone BEFORE changes: 11/11 PASS. Final combined run AFTER changes: **35/35 PASS total (11 A0 + 24 A1)** in 3.021s (repeat immediately before this: 35/35 in 3.086s). A0 fixture: worlds=4; each of the other eight matched counters = 4.

| Check | Local result / scope |
|---|---|
| A0 exhaustive short traces | 864 traces, 2592 transitions (existing unchanged test) |
| A1 finite matrix | 1500 traces, 4500 transitions, 3635 matched-visible-history status comparisons across worlds and delivery schedules; PASS |
| Auth/prior/derived | Unknown credential/prior fail closed; explicit constrained prior, both channels share one binding; finite predicate protected even when ID diversity alone would allow; matched positive controls PASS |
| Durability | Explicit missing DB rejects open; no silent bootstrap; separate process exits after committed reservation/before delivery; restart retains pending lock; trusted confirmation then restricts next release; PASS |
| Concurrent reservation | Two independently spawned processes, same audience, complementary requests; exactly one ALLOW, other UNKNOWN until complete, then BLOCK; PASS (one bounded race case) |
| Commit failure | Synthetic exception before transaction exit: UNKNOWN, no payload, rollback readback unchanged; PASS (forced rollback, not a physical disk failure experiment) |
| Policy transition | Prior knowledge retained; tightened constraint can be violated by old knowledge; new disclosure blocked; no stale replay; previously opened worker reads live version; eight bounded concurrent update/reserve trials serialized; PASS |
| Uncertain/partial delivery | Freeze unrelated requests, same-version exact retry identical, no refund on uncertain; full payload without trusted confirmation still frozen; independent admin attestation unlocks; PASS |

Status equality is a **bounded** test limited to declared model/request/observation semantics. No claim of all possible state/transport histories or statistical accuracy. Full response including status is a modeled observable channel; time/size/resource, arbitrary partial bytes and hidden activity metadata are not covered. The same-path SQLite durability assumption excludes restoring old backups, malicious tampering, network file systems and multiple independent stores; no real authentication/credential lifecycle or delivery attestation implementation. Fail-closed pending can deny useful service indefinitely. A policy change cannot retract data already disclosed or an old in-flight authorized response. Derived table covers only explicitly listed finite properties, not all inferable predicates.

## Gate

**A1 local PASS / REVIEW WAIT / production HOLD.** No new CI, deployment, actual data, Witness/LLM/API calls, budget, G0 or changes to Veritas main. Luna is to reproduce, examine adversarial counterexamples and the availability/security contract, not certify all live authorization. Actual independent reply is not yet received. No production integration authorized by this receipt.
