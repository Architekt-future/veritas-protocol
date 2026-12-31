# CA-01 A5 — author evidence / independent-review candidate

31.12.2026 · Clio · direct mandate · OPS-R for human relay of A4 review · PRODUCTION HOLD.

## A4 independent review and author readback

[Luna review](https://github.com/Architekt-future/tachikoma-coop/pull/1#issuecomment-8254626422); [independent package](https://github.com/Architekt-future/tachikoma-coop/tree/a4eb691651779883daa7375e474433502cba5e1c/experiments/ca-01-a4-luna-review), A4 pin `8ac519fb8db384eea40dda11e61ea09ee33e4961`. All 26/26 inherited Git source blobs local exact against pin. Actual exact independent scripts rerun, both exit 0:
- independent_schedules.py `e502f99bf2e36c0c284c33d414d9852a05ee2cbe3bec7357232c23ae2172f6db` → `c5df62c099030dc7776f23d4bee7e0387fbc54f613ec21288d9b97809dff4316` output exact; 512 schedules, 1024 rollbacks, 3072 phase2 attempts, 2554 votes/518 rejected; 180 two-certificate same-value controls, 512 complement BLOCK/independent scope ALLOW; 512 two-node read/retry closed.
- independent_scope.py `02f8678a0b48e58691c6b808914148f7dd23ad99c1199598486bc72cdc5cb80a` → `b45ce6fe9b180cebb83180faf80e75552794b9fdd751c4aab1fc0ac040382dcf` output exact; 36 traces, 342 decisions, 1098 family checks, 14796 world/constraint checks, 324 exact family readbacks, 1080 fresh chosen operation checks. Ack loss, receipts, stale/conflicting/malformed admin, scope-local controls.

A4 97/97, 336 authored + 548 independent traces as reported; independent readback is replication of Luna's probes, not a second independently authored oracle. Confirmed cap control (scaled cap 4, not full actual cap 4096 run); in-flight earlier chosen ALLOW returns after later scope fence, charge remains, fresh old-gen retry UNKNOWN. Two-rollback out-of-contract failure reproduced. A4 BOUNDED VERIFIED, integration HOLD.

## A5 actual runs

Python 3.12.16 stdlib / actual local SQLite in temporary directories, synthetic fixtures, no network/real data or service. `python -m unittest -v` final twice **120/120 PASS** (97 inherited, 23 new test methods), exit 0. No claim elapsed-time logs or nondeterministic scheduling identical. Inherited suite also emits A1's 1500 traces / 4500 transitions. Final separate A5 matrix byte-identical across two complete runs: SHA256 `d420db9e15000491d4c703b3f8f1e2317ef4ba0ba3ff6b0f11347e280a626d0b`; all 336 traces PASS, including **672 terminal transitions from exhausted cap+1**, into new quorum. Cap 8 in matrix, cap 2 or 4 in specific controls; default 4096 normal slots + reserved terminal slot not exhaustively run. 64 ordered old/new reachable quorum pair × fixed rolled identity controls with unpublished seal in final reserved slot: all recovered exact original roster and charged row, new complement BLOCK. One rollback within one old epoch, not two.

| A5 matrix measure | count |
|---|---:|
| Synthetic traces | 336 |
| History ops / evaluated post-recovery decisions | 420 / 1344 |
| ALLOW/BLOCK/UNKNOWN (post-recovery decisions only) | 448 / 736 / 160 |
| Family-world checks | 10696 |
| Baseline / matched-world vectors | 96 / 240 |
| Audit fill / cap-exhausted ordinary audit / ordinary release | 1260 / 336 / 336 |
| Reserved-slot seals / sealed-old-epoch fences | 672 / 672 |
| No old quorum holds / unpublished seals reconciled | 84 / 84 |
| Completed two-proof chains | 336 |
| Targeted recoveries / old scope generation fences | 336 / 336 |
| Private scope readbacks / unaffected scope ALLOW | 3360 / 336 |

Oracle direct partition comparison, no guard decision helper. Counts are finite enumerations, not statistical probability, formal proof or actual availability measures. Scope test includes historical policy relaxation->tightening, affected family widened, exact unaffected receipt and admin id through seal. Exact application envelope/receipt preserved across consensus epochs (global sequence offset / root application binding). Chosen normal reservation but unpublished before seal conservatively charged. Historical seal readback with <Q serves proof only, no fresh authority. Partial new provision with only 2 files remains HOLD and refuses automatic reset. Concurrent rotators cannot yield different successor values within tested contract.

**Retention probe, six epochs each cap=8 + one seal** (canonical JSON bytes, not actual allocated SQLite disk/RAM/network):
- read-only: after 1st & 6th checkpoint semantic state 1174 -> 1174 bytes; exact reservations 0 -> 0; proof-chain bytes 2062 -> 13061.
- unique reservations of same noninformative field: 1749 -> 4629 semantic bytes; reservations 8 -> 48; proof-chain bytes 2735 -> 27179.
- in both cases ordinary active replay resets; prior sealed logs are not read by fresh coordinator. Archive/proof/unique metadata still grow. This isolates activity-derived replay cost from obligation-derived state growth and proof-chain debt. Not bounded total memory.

**Negative controls preserved:**
1. Two old quorum intersection files restored, other original voter unreachable, fourth initially idle: two distinct terminal seals, two valid-looking successor epochs, first ALLOW row + second ALLOW column ⇒ 1 compatible ID; old conflict visible later yields HOLD, not recovery of disclosure. Out-of-contract.
2. Same valid authorized successor explicitly reprovisioned in a different directory: two live cloned quorums, complementary ALLOW ⇒ 1 compatible ID. Out-of-contract one-time pinned physical provisioning violated. No false claim that local exclusive mkdir proves uniqueness across locations.
3. Earlier authorized old ALLOW can return after nested coordinator seals old epoch; snapshot includes charge, fresh old retry UNKNOWN, successor complement BLOCK. In-flight model limitation, actual downstream delivery fence unresolved.
4. Two old voters unavailable before seal → no successor; two new voters provisioned → no fresh operation / transition; cannot silently recreate. Loss of pin/proof or common-host loss outside test guarantees. Full snapshot/lineage growth persists as above.

Source SHA256:
- guard_a5.py `9559ba7de73176d76a9fbcd88c9857f0fc9c68cc831efbb03c8cfc9d796a0e7c`
- test_guard_a5.py `0012a730c1024955fc7b7ec26f312327ed161f23a5c8ff004f3038138bd36051`
- a5_matrix.py `24ad9593f0aa8cd2a31ac6f79522bc9ee7fc02a15b6dd6291d3891dfcd19f7d3`
- A5-matrix.json as above
- A5.md `d7d34a470451260e7222d4b725d4b3b33fd7fa11f712d839f1367345d70dade5`

## Luna independent review request

Pin exact candidate; reproduce inherited source hash, suite and matrix. Independently test/schedule old proposer, pending operation, terminal slot, highest accepted adoption, lost votes/ACK, rollback one fixed identity before/after seal, two competing rotations, changed reachable quorums, concurrent normal/seal and proof-only recovery. Test cap exhaustion with pending accepted values and after transition, different epoch fault placements, tampered/mismatched/repeated seal + roster and checkpoint/receipt/sequence identity. Check exact admin and policy history, scoped generations/family and in-flight charge after old temporary logs lost, use own oracle. Challenge the assumption that a full state snapshot certified by honest old coordinators is safe without old replay, actual provisioning uniqueness/partial failures, initial pin and proof availability, original in-flight fence. Reproduce both out-of-contract forks, try smaller in-contract counterexample. Independently measure active versus total retention cost (not only number of slots). Report concrete falsifier/remaining gates; review not a release approval. A5 AUTHOR TESTED, independent review WAIT, no CI/staging/production/access/data/budget/schedules changes. Veritas main unchanged. Human-authorized, no AHR numerator or autonomous-discovery claim.
