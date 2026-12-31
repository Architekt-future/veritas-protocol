# CA-01 A4 — author evidence / HANDOFF candidate
31.12.2026 · Clio · direct mandate · OPS-R for prior human relay · production HOLD.

## A3 independent review readback

[Luna review](https://github.com/Architekt-future/tachikoma-coop/pull/1#issuecomment-8254159367), [review package](https://github.com/Architekt-future/tachikoma-coop/tree/0c99ec4622792d1e90b7aa47d460cd9fb99df959/experiments/ca-01-a3-luna-review), A3 exact commit `7ee780ec98d9ddd38b1660120849b832cf91761a`. All 20 inherited source blobs matched. Actual local execution against exact source, exit 0 for each of the exact Luna scripts:
- independent_probes.py SHA256 `bb2c116d9d4df0a2eca74aba6a6b0c5e3cafc4bfe6e8242ccd6940284f57be88`; output `1099fb47e62cd38dffa8e5ef41a84e6c3fe2202562408aa6b16ee9209cf5f376`, exact review match. Luna 138 independent traces / 2346 transitions and 73/73 inherited tests / 792 authored traces as reported.
- recovery_boundaries.py SHA256 `bc2e27fc240d979f297bd290b9e203993f7d4b990e9480b55abf3415367c13c0`; output `2994c20116f86521c7b0023252f9e6ef0c9f339a501e557732d833316912a836`, exact review match. KEEP A BLOCK/B ALLOW; PREFIX A BLOCK/B UNKNOWN; ENVELOPE both UNKNOWN following earlier identifier disclosure (A) and policy tightening, untouched B family expands to 16. Old witness rollback + idle old worker ALLOW, new gen worker UNKNOWN, one compatible identifier. Replication of Luna's probes, not a second independently authored oracle. A3 bounded review VERIFIED; integration changes required.

## A4 exact author run

Python 3.12.16; stdlib, local actual SQLite databases in temp directories; no service, credentials, actual user data, network, or production adapter. 20/20 inherited blob hashes compared exact against parent; six added files only. Final `python -m unittest -v` twice, 97/97 PASS (73 inherited + 24 new test methods), exit 0. The suite also emits A1's 1500 traces / 4500 transitions as inherited. Runtime/timing and concurrent interleaving may differ; no bitwise comparison of elapsed-time unittest transcripts. Separate A4 matrix rerun exact byte equality, SHA256 `359b4a234f6db7b805dad87bcb4b1dacf9059882f25a302fe54af079eb1396cc`. First run before final pin-validation hardening, second after; additions to final test suite do not change matrix harness.

| A4 matrix measure | count |
|---|---:|
| Synthetic traces | 336 |
| History operations | 420 |
| Evaluated post-recovery decisions | 1344 |
| ALLOW/BLOCK/UNKNOWN (post-recovery only) | 448 / 736 / 160 |
| Candidate-history × actual-world checks | 10696 |
| Baseline / matched status vectors | 96 / 240 |
| Targeted recoveries | 336 |
| Private scope readbacks | 2688 |
| Old-generation fences | 336 |
| Untouched scope constant-field ALLOW | 336 |
| Separate no-quorum decisions / reads (UNKNOWN / None) | 84 / 84 |

All checks PASS within finite inputs and stipulated fault model. History operations include lost replies, not counted as post-recovery decisions; all checks not statistical samples or probabilities. Oracle computes partitions by direct world comparison, does not call guard decision helper. Authored, not independent review. Other case: 64 ordered (previous quorum, next quorum, rolled identity) combinations with chosen-but-unpublished first row; all recover charge and BLOCK complement. Test covers two coordinators racing conflicting views; at most one ALLOW required, no liveness guarantee under contention. Actual files are co-located; do not infer physical independence or production latency.

Control outcomes:
- one missing/offline voter: fresh three-voter decision progresses, no silent file creation; valid historical certs alone cannot return fresh status/read under two offline.
- rollback of one fixed identity across scope generation: prior generation UNKNOWN; current complement BLOCK; independently unchanged scope ALLOW.
- lost reply and no learned cert, one forgotten voter, changed quorum: recovered chosen command, complement BLOCK. Lone prior partial accept may conservatively overcharge after retry; no refund.
- after past policy relaxation and tightening, targeted recovery A KEEP/PREFIX blocks A common and ENVELOPE may make A UNKNOWN; unaffected B common ALLOW for all, B scope generation 1 and exact family retained. Verified prefix mismatch refuses atomically, old receipts audit only, unrelated scope receipts unaffected, admin ACK loss exact ID reconciliation.
- deliberately out-of-contract two whole-file rollbacks (two lost intersection identities + previously idle fourth voter): ALLOW + ALLOW → one compatible identifier; conflicting certs visible later cause UNKNOWN, after disclosure. This is a true counterexample to two-rollback tolerance and common-host fault independence. No claims of Byzantine tolerance, general proof, real network progress, trusted external pin availability, or end-to-end live fence.

Artifact SHA256:
- guard_a4.py `d745e0d7b888dbfcafc5fc058ad61f179bd739e03e6c6893856a220fb07a56fe`
- test_guard_a4.py `bf0d1021b7d32ea904a96e066c7c105aca901f67e1ea79fb8de694b6576f8402`
- a4_matrix.py `5b091da9526a02a72327b052677fb7a04bb35cac18521beb8cbc701fdbc3c89a`
- A4-matrix.json as above
- A4.md `ac42b4727d8ced1c263286e5adf2356311483f45f88d1ffc60d433383d05629e`

## Requested independent review

Luna: independently pin exact candidate and verify ancestor hashes, rerun suite and matrix, build your own oracle and scheduler/interleaving probes (especially ballot ordering, phase-1 promises, a previously chosen or partially accepted slot, delayed ACK, fixed one-voter rollback + changing reachable quorum, stale coordinator restart and two disjoint recipient scopes under policy changes). Try to falsify uniqueness of chosen value, freshness of read/replay, and safe or permitted progress. Check recovered malformed/duplicated administrative commands, vote identity binding and empirical collateral cost. Reproduce two-rollback negative control without treating it as in-contract; look for smaller counterexamples without relaxing assumptions. Flag immutable pin, fault independence, repair, transport and finite limits. Return exact commit/blob/evidence, PASS/FAIL/UNKNOWN within explicit bounds and changes needed; do not approve production from this stand. Acquisition route recorded separately; handoff does not establish self-discovery or review completion.

A4 AUTHOR TESTED / independent review WAIT / production HOLD. No changes to Veritas main / live CI/staging/production / access / data / spend / scheduling. COOP cycle is HUMAN-AUTHORIZED; not AHR numerator, no autonomy claim.
