# A2 author evidence / 31.12.2026

Python 3.12.16; SQLite 3.55.0; stdlib only. Local directory reconstructed
from A1; inherited eight Git blobs matched review manifest:
README.md 97718371d30920040c244751aaf641253d87473a,
fixture.py afea3cf3a19c586ba9d1753ec37f73bc042a9019,
guard.py df9f621cd10066b849e3a6e5e196bdc17529e734,
test_guard.py cc4db5138b350838140528c987d4a9b4da0ce4e7,
guard_a1.py 6b897e97934255d569cb3079456e77654051c239,
test_guard_a1.py d566902b97a2f9cc82aaf1c7bde3983e2905cd92,
A1.md fcd7aecdb7a5e5b34f3792be13fa7f35ae9cfde0,
A1-evidence.md 33b7e2913a80c0efa011d466200192a3cde494c5.

Executed twice after final source change:
- PYTHONDONTWRITEBYTECODE=1 python -m unittest -v: 53/53 PASS, 3.376s and
  3.458s (11 A0 + 24 A1 + 18 A2). The run includes A1 1500/4500/3635 and A2
  direct 2560-case oracle (nonempty priors of five worlds including duplicate
  ID, four thresholds, eight shapes; independent formula inside authored test).
  Runtime differs; not a claim log bytes identical.
- PYTHONDONTWRITEBYTECODE=1 python fixture.py: all eight A0 counters 4, worlds 4.
- PYTHONDONTWRITEBYTECODE=1 python a2_matrix.py (twice; cmp exact): A2-matrix.json.
  2916 fixed traces, 11664 transitions (6156 ALLOW / 3240 BLOCK / 2268 UNKNOWN),
  11664 global-status baseline checks, 72576 possible-history/world checks
  (including repeated equivalent subsets), 2052 complete and 4104 incomplete
  delivery attempts among ALLOW. Independent authored oracle and across
  actual-index/schedule comparisons; 3 sequences × 3 policies × 3^4 schedules
  × 4 actual worlds. Not independent statistical cases. Matrix uses direct
  authority; actual SQLite adapter fault/restore and thread tests separate.

SHA256:
- guard_a2.py b89818a6dbbe5b70776325b3af360137f25e7c7bbdc34d4040be5feba1e0d4b4
- test_guard_a2.py 972e35b18fa1f634c22e0b80fb2bf8ffc7410416ddcb834707335d3cf667077d
- a2_matrix.py 340b127d66e5936cd101830bbb4157f00a60a34fa19df892577e1beb9b535977
- A2-matrix.json f7029d9d07d0ea3bb18889b0981f723925c25a3bc9721df16b8c376c184a397a
- A2.md 5fdd103d20a159ea592bf68720eaf1caee9f31e1cac533da63fbc740e5ba12ce

## Targeted evidence / comparison

| Condition | A1 Luna evidence (previous review) | A2 authored probe |
|---|---|---|
| Lost payload, false complete | trusted Boolean clears freeze; differing status leaks | Boolean/forged receipt rejected; complement BLOCK across 4 worlds, common ALLOW |
| Trusted signer lies (out of receipt assumption) | false completion weakens guard | valid MAC can falsify audit confidence but cannot expand authorization; complement BLOCK |
| Genuine old SQLite backup | restored ALLOW complement | real old valid checkpoint reconciled to live same authority: BLOCK complement, ALLOW common |
| Whole authority + cache rollback | explicitly outside A1 | direct privileged restoration of entire simulated authority + cache produces ALLOW complement; excluded negative control, unmet gate |
| Cache tampered / future / missing | authoritative local file assumption | UNKNOWN, no new reservation; chain corruption UNKNOWN |
| Same-scope 2 cache files, threads | separate stores outside model | one ALLOW+one BLOCK, one reservation, shared authority lock |
| Authority unavailable | not an independent authority | UNKNOWN even fresh/replay; recovery to same authority preserves charge, common ALLOW |
| Ack lost after reservation/cache failure | UNKNOWN/no payload, pending frozen | UNKNOWN/no envelope, charged retained; complementary BLOCK, exact retry ALLOW |
| 32 noninformative after no-op bump | 32 UNKNOWN | 32 ALLOW with old replay UNKNOWN and complementary BLOCK |
| Asymmetric confirmed history | A1 conditional safe progress | intentional A2 penalty: confirmed A-branch complement ALLOW in A1, BLOCK in A2 |
| Receipt mismatch & partial | Boolean trusted by definition | scoped HMAC exact body and actual whole bytes; modified fields/epoch/seq/scope/version/request/digest/signature rejected |

No live identity/provider/remote transport, no production or security
certification. In-memory authority not durable, no real multi-process
coordination, no true nonrollback root; losing it blocks or requires proof of
recovery. No evidence that it is possible/affordable at production scale.
Author tests are not independent review. Verdict A2 LOCAL BOUNDED PASS /
INDEPENDENT REVIEW WAIT / REAL INTEGRATION NOT RUN / PRODUCTION HOLD.
