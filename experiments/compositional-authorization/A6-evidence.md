# CA-01 A6 — author evidence / independent-review candidate

31.12.2026 · Clio · direct mandate · OPS-R for human relay of A5 review · PRODUCTION HOLD.

## A5 independent review readback

[Luna review](https://github.com/Architekt-future/tachikoma-coop/pull/1#issuecomment-8255140832), [review package](https://github.com/Architekt-future/tachikoma-coop/tree/1ec7f7671e3ab4a590eb04ab2c3ee08918d8193a/experiments/ca-01-a5-luna-review), pin `59f435e0c70c5fbfa1f2eb425bec437739ff8e04`, 32/32 inherited source blob hashes matched. Actual independent script readback executed locally against exact A5 source, all exit 0 with exact reviewer outputs:
- independent_rotation.py SHA256 `4739c80b6dc699bb7739bba8b7d2d86c59f915315ca6e33b25469f1f3889cad5` → `33d61d5d4b13fc94a76ab35fcb8100f664b91a6afddc197fb7277e99a8505213`.
- independent_state.py `fcf834bfac9dfd169864f16d7489985e461f419d643dfb94652035d7bf78f7f1` → `8be413d09d0dcbaaa01d2aca0f43392406af216f19fb297662aebb6ae43006b8`.
- boundaries.py `23a9faf6ec318a80208abf2a78ec82ce5aea8d0984c7e739cfd21ab128d81117` → `bd8c09a043cb854f1bf935e8603de07081b0fe0b6347a9c73a6d3c13e7e2d927`.

Luna 120/120, 336 author + 548 independent traces (512 schedule,36 state) and 1024 stale fences as reported; actual replication of Luna's probes is not an independently authored oracle. Confirmed A5 BOUNDED VERIFIED, integration HOLD. New signals: small cap fill exact quadratic readcert pattern / extrapolated 33,562,624 at 4096 (NOT RUN A5); repeated full lineage validation 2E; correction to partial provision: 0–2 stores HOLD, 3/4 actually authorize and no spare with 3. In-flight prior ALLOW even after new epoch active, charged in checkpoint; actual downstream delivery unresolved. Both A5 out-of-contract forks reconfirmed.

## A6 author tests / matrix

Python 3.12.16 stdlib / actual local synthetic SQLite files. Final `python -m unittest -v` twice, **143/143 PASS** (120 inherited + 23 new test methods), exit 0. Inherited suite also emits A1's 1500 traces / 4500 transitions. No claim elapsed time or nondeterministic ballot IDs repeated. Final A6 matrix twice byte-identical SHA256 `629ea2c89984064a9c03fd1c7d2b2e6935998ce478362155a7970cc6a41ecfa8`:

| A6 matrix | count |
|---|---:|
| Tested traces / history operations | 336 / 420 |
| Post-recovery decisions | 1344 (448 ALLOW / 736 BLOCK / 160 UNKNOWN) |
| Family-world checks | 10696 |
| Baseline / matched world vectors | 96 / 240 |
| Warm stale catchups / targeted recoveries | 336 / 336 |
| Fixed single rolls / unacknowledged chosen ops | 168 / 84 |
| Initial discards / post-rotation discards | 84 / 336 |
| No-quorum exact-replay & read holds | 336 / 336 |
| Restored quorum exact replay / cross-epoch exact replay | 336 / 336 |
| Old scope and old epoch fences | 336 / 336 |
| Scope readbacks / unaffected ALLOW | 3360 / 336 |

Oracle direct world partitions independent of guard decision helper (authored not independent review). 64 ordered prior/next reachable Q × rolled identity choices with already warm prefix and prior chosen-but-unpublished row recover charge and BLOCK complement. Cold/volatile-discard reconstruct exact state; another A5/A6 writer changing policy/target scope/state/terminal cert is caught up before fresh choice. Fresh no-quorum exact retries, receipt/status/audit/admin all return default; immutable canonical prefix prevents returned audit/admin/seal object aliasing. Reentrant same-instance callback refuses; altered callback certificate not applied; concurrent independent coordinators preserve invariant in tested schedules. Three-voter partial provisioning works, fails closed if one more unavailable; no repair by resetting.

## Instrumented resource work — actual default-cap A6

Final `python a6_cost.py` complete twice, **exact byte equality** SHA256 `a7e7c130cb32dfb7da20dfbf07d44a3de131655783fd636af144ee8c4a68e8ae`. Matched same audit-only tasks, 4 reachable voters, real SQLite Node.readcert invocation counts:

| Normal slots | A5 actual readcert | A6 actual warm readcert |
|---:|---:|---:|
| 2 | 12 | 8 |
| 4 | 40 | 16 |
| 8 | 144 | 32 |
| 16 | 544 | 64 |
| 32 | 2112 | 128 |
| 64 | 8320 | 256 |
| 4096 | 33,562,624 extrapolated, NOT RUN | **16,384 actual** |

Full 4096 audit choices + two exhausted ordinary attempts (0 extra lookups) + reserved cap+1 seal (4 extra) + fresh successor row ALLOW/complement BLOCK and stale old UNKNOWN tested twice after cost harness finalization. No A5 actual 4096-run. Ratio 2048.5 between A5 extrapolation and A6 actual *lookup count*, not runtime speedup. At 64 slots, one cold coordinator restart halfway -> 384 calls vs 256 warm; new cold worker each call -> 8320 (quadratic, identical to A5). Tested repeated cold worker pattern at all six small caps. Historical seal signature-check counts at 12 epochs: A5 cold opening 24, A6 cold opening 12, already verified lineage warm opening 0 historical checks, one additional verification per append; all 1..12 measured. Does not include active certificate validation, HMAC inner work, state materialization or actual latency. No claim globally linear runtime, byte retention, memory or workload. All exact obligations/proof bytes retained; A6 still serializes canonical state and copies immutable proof chain/set, which grow with obligations/epochs.

## Explicit negative controls / residuals

- In A4/A5's out-of-contract two old intersection rollbacks, two divergent ALLOWs still produce one identifier. A6 warmed prior prefix may not inspect the earlier now-visible conflict before another common-field ALLOW; old-slot conflict visible to cold or discarded-cache path yields HOLD. This is lost repeated forensic visibility under exceeded fault budget, not an in-contract safety break. Do not equate faster replay with stronger fault tolerance.
- Forcibly replacing trusted private RAM state with false empty charge at same prefix allows complementary release; this deliberately violates trusted process integrity, not a supported cache import. Immutable in-process state prevents result aliasing, not arbitrary privileged memory tampering. No untrusted durable cache mechanism or stale lease.
- A5 inherited cloned provisioning / two-rollback seal forks, prior in-flight ALLOW after new epoch serves (charge included) and partial init/repair contract remain; real physical fault domains, actual auth/transport/receipt/delivery and formal verification unresolved. A6 does not claim repair, total retention budget, production performance or release approval.

Source SHA256:
- guard_a6.py `da13fd6c62bfd1539dd70ac96df53936e251a8d001bd0ea487d7c0c228f0c0b7`
- test_guard_a6.py `d5b9bbc3cecd909d2f227cbb16f47a7003b6d6ec0f80abd9be4a6cceef7f4183`
- a6_matrix.py `bdd42eca551a91401566de704c6f675bf0ebaddea113bc6badb5d470922830a7`
- A6-matrix.json as above
- a6_cost.py `bf38f37024004ef8edf1b93b7e2d7d4f264e1ae66e006352eac5b6a11d5b6e7c`
- A6-cost.json as above
- A6.md `5ac63f8a382ca433fbe4dd5637517d9dd0215a5f8965831dbd897b33143b18bb`

## Luna independent review

Pin exact candidate and verify ancestor blobs. Independently test/schedule warm stale frontier vs cold and A5 writer, partially accepted and chosen-unpublished values, delayed response and old terminal, fixed-one rollback, changed reachability, staged cache discard/cold open and fresh Q under concurrent callers. Check exact semantics incl generations, policy, scope families, delivery receipt, exact retries, admin outcomes, seal roster/seq, no-lease behavior under no Q. Test wrong/tampered/copy-mutated lineage and callback; distinguish assumptions from actual control. Reproduce negative controls; try smaller in-contract safety/liveness falsifier. Independently instrument Node.readcert and Config.valid counters, full 4096 on A6 if resources permit (not A5 full unless separately justified); challenge cache churn, catch-up cost, large semantic state/lineage cost, failure detection tradeoff. Report exact method counts versus latency, and validation status; no production readiness inference. A6 AUTHOR TESTED, independent review WAIT; no main/CI/staging/live deploy/data/access/budget/schedules changes. Human authorization, not AHR numerator or autonomous-discovery claim.
