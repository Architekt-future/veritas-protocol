# A3 author evidence · 31.12.2026
Python 3.12.16; SQLite 3.55.0; local stdlib synthetic fixtures. A2 parent
3cc085485093a05422e08b6010fa5fe312ab9af2; 14 inherited Git blobs checked exact,
including A2-evidence ede72845d555315ab4208ff1942bb7041a746272. 
Readback of Luna's A2 independent review [073481d](https://github.com/Architekt-future/tachikoma-coop/tree/073481db1bb0a6c9db743deb7ccb99a8f79bdda9/experiments/ca-01-a2-luna-review):
exact independent_probes.py Git blob 71655e1e09510ba37b07ace299d2a6b25516e53e,
SHA256 7c7d094b76bb18496e53a8a9a71058ea760bac7e415a48608372eacb6a0f5fe5,
execution with unchanged inherited A2 modules exit 0, output SHA256
8f1883c937aec2b35e93fa8a545bfaff8fb56431eb5d4c2096dd6d9e42a690f9 exactly
matches her receipt; 630/10080/240408, 600 matched vectors, all reported
integration controls reproduced. This is replication of her probes, not a
second independent oracle or an A3 test.

## Final local runs
- PYTHONDONTWRITEBYTECODE=1 python -m unittest -v twice: **73/73 PASS**,
  3.948s/3.626s (11 A0 + 24 A1 + 18 A2 + 20 A3), inherited A1 matrix
  1500/4500/3635 and A2 2560 direct oracle. Runtime not identical.
- PYTHONDONTWRITEBYTECODE=1 python a3_matrix.py twice, cmp exact output.
  792 traces / 2376 transitions (1144 ALLOW / 539 BLOCK / 693 UNKNOWN),
  2376 across-actual-index status baseline checks (includes first baseline
  instances), 7128 candidate-history oracle evaluations. For two world
  families totaling 11 actual-world choices, 6 prior charged sets,
  3 modes, 4 sequences. Each trace uses real temporary witness SQLite,
  direct transaction path; distinct worker/cache/IPC behavior in unit tests.
  Every admitted transition passed separate brute-force oracle for actual
  charged history and candidate family. Authored finite matrix, not
  independent review or statistical estimate. No attempt to claim all
  interleavings. 
| Mode | ALLOW | BLOCK | UNKNOWN | Steps |
|---|---:|---:|---:|---:|
| KEEP (surviving charge family) | 506 | 286 | 0 | 792 |
| PREFIX (widen from trusted subset) | 374 | 187 | 231 | 792 |
| ENVELOPE (complete fixed-history possibility set) | 264 | 66 | 462 | 792 |
No unsafe ALLOW in declared matrix; no false assertion that KEEP recovered
full audit or that all UNKNOWN were impossible to serve with better evidence.

SHA256 exact:
- guard_a3.py 6d52fd565acbbc2324931777c882d9591e3be06363cc18e050d6b72076327e94
- test_guard_a3.py d832561d82b26b64bf825ebea34ad1727f1e8273667b1abddf12d95b92e4c709
- a3_matrix.py a254917b5e1dec088354b25964556d0583370b4541fccf773540618e30
- A3-matrix.json f3340a2b8f070e37b9f07de16b2ab317a3da8fe81f451b43aee10f8bbedf60e3
- A3.md edbb6e992ce9a7d1652e43c97c0119af14ff7b76281e923fd17a019834dce888

## Targeted comparisons / limitations
| Condition | Actual A3 lab observation |
|---|---|
| Luna's A2 negative: primary authority rollback w/ idle untouched cache | A2 probe reproduced idle ALLOW; A3 changes architecture, primary replica rollback only, witness intact: active and idle complement BLOCK, common ALLOW. Both caches left untouched at fault. |
| Primary lost, projected knowledge survives | no action with missing primary; trusted KEEP fences prior gen, fresh replica/current worker complement BLOCK/common ALLOW, old ID and old receipt UNKNOWN. |
| Recovery PREFIX / ENVELOPE | certified subset of prior family verified, widen only; false prefix rejected; ENVELOPE common ALLOW but complement/row UNKNOWN. KEEP after ENVELOPE cannot restore precision. |
| Old policy changed | broad 16-history envelope (all 4 fields' subsets), common UNKNOWN, identifier BLOCK; no current-rule amnesia. No-op fixed envelope preserved. |
| Witness temporarily unavailable / wrong epoch | fresh, exact replay and complement UNKNOWN, no bootstrap; restoring same file recovers. |
| **Own witness coherent rollback** | deliberate outside root assumption: active newer primary/cache UNKNOWN, legitimate idle separate primary/cache ALLOW complement. This is the shifted trust boundary, not solved. |
| Durable witness restart and contention | new Python process opens same witness file; complement BLOCK/common ALLOW; two concurrent Python processes one ALLOW+one BLOCK under SQLite serialization. Same host/filesystem, not tested independent physical service. |
| Fencing between reserve and postcommit sync | original worker receives UNKNOWN/no envelope, old generation denied even with existent primary; new gen complements BLOCK/common ALLOW. |
| Postcommit cache ACK loss | reservation durable, UNKNOWN, private status RESERVED, exact same-gen retry ALLOW, complement BLOCK. |
| Receipt ACK loss / admin result loss | private receipt_status CONFIRMED after UNKNOWN, repeat idempotent; policy/recover exact op ID/body readback historical outcome, conflicting ID/stale fresh admin rejected, read current generation before attach. |
| Delayed receipt, old ID | within same gen and older policy receipt audit-only CONFIRMED, old replay UNKNOWN; old-generation metadata deliberately absent (UNKNOWN), not reconstructed. |
| Dishonest signer / corruption | valid lying receipt may falsify audit but complement BLOCK; bad/partial receipt rejected, body checksum mismatch returns UNKNOWN. No malicious-tamper claim. |
| Same scope vs independent declared scope | same-scope complement BLOCK, separately declared scope positive ALLOW. Real independence not established. |

The surviving root is a compact durable *decision projection* plus current
generation metadata, not full audit recovery, and controlled precision
widening requires previous family containment checked from live state.
No arbitrary external history import. File-level root loss/rollback across
all anchors remains unresolved; no real monotone/quorum evidence.
No actual external transport, production, real auth, data, API/CI, staging
or cost changes. Readback/author evidence does not confer deploy authority.
A3 LOCAL BOUNDED PASS / INDEPENDENT REVIEW WAIT / REAL ROOT & INTEGRATION NOT RUN /
PRODUCTION HOLD.
