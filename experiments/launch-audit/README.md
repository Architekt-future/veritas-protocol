# Launch audit: Veritas experiments

## Observed paths

- **Write:** the GitHub App could read but returned 403 for a contents write.
  The owner's existing Git credential helper pushed the narrow experiment
  branch; the remote SHA was independently checked. No change to main.
- **Test:** local unit tests did not establish that GitHub could run the
  same plan or parse the Python sidecar. The new secretless branch check
  runs on push, with read-only permissions, no deployment environment,
  no credentials, no API calls and no changes to scientific criteria.
- **Launch:** the older protected launcher loaded a new request and
  skipped a duplicate, then ran its single fixed paid plan. It cannot run
  newly invented plans. The environment had zero allowed branches and
  17 exact allowed tags; the scarcity tag was not among them. Push
  approval is unrelated to these settings. Tag creation is not a test.
- **Recovery:** the GitHub integration could not re-run the older workflow
  (403). The owner's browser did. Re-running is tied to the original
  workflow revision and the 30-day window, not a durable queue.
- **Journal:** verify actual GitHub job steps and the Supabase reservation,
  case events and digest separately. A green no-op is not a model result.
  A reserved slot with no final digest is not permission to retry.

## Changes and reproducibility

The independent branch workflow tests all scarcity cases and the launch-state
classifier before any paid setup. The read-only classifier consumes only
observed facts (never credentials) and names one next step. It never writes
a setting, creates a tag, reserves money or starts a run. Free-form push
approval cannot substitute for witnessed tag protection or environment access.

    node --test experiments/launch-audit/route.test.mjs
    node experiments/launch-audit/route.mjs scarcity-v1 evidence.json

For evidence, use codeSha, tagSha (null means verified absent), explicit
verifiedExactProtection and verifiedExactEnvironmentTag (true only when read
back), grantMicrousd, runStatus, claimed and modelResult. Unknown is not yes.

## Next infrastructure change, not enabled by this audit

Use one reviewed protected launcher release with a bounded catalogue of
synthetic plans. Each request transfers a plan ID only; no source files,
URLs, prompt text, model switches or secret-bearing deployment access.
Each new plan version needs code review, but requests within the reviewed
catalogue should not need a new tag. Keep the environment scoped to the
exact launcher release, not to the writable request branch. Use a single
bounded reservation per slot and explicit reconciliation of incomplete runs.
A durable dispatcher must pass a zero-cost duplicate/replay rehearsal and
have an authorized invocation path that does not depend on a human's browser.
Do not add branch secrets or replace the existing one-shot protections.

## Shared catalogue smoke test (no API)

```sh
node --test experiments/launch-audit/catalogue.test.mjs
node experiments/launch-audit/catalogue-smoke.mjs /tmp/new-launch-journal.jsonl
```

The only input on the data channel is canonical JSON with one field, e.g.
`{"scenario":"scarcity-arena-v1"}` (no trailing newline). A fixed catalogue
owns the revision, request count, cost bound and stage counts; the request
cannot choose code, an executable path, a ref, or a budget. A separate
authorization must match the catalogue amount exactly. The smoke command
simulates 48 arena requests and 128 continuity requests, then replays
the first request to verify that it is not charged or executed twice.

This verifies a single-process reference state machine and a local case
journal, not a protected deployable launcher. Synthetic case IDs are not
research data. Production needs a pinned reviewed dispatcher, independent
grants, one atomic global-budget/one-use claim in durable storage, durable
case events, whole-envelope token preflight, and interrupt/replay tests
across processes. Nothing in this prototype changes existing workflows,
secrets, tags, scopes, DB records, or bills. The two example caps sum to
236,544 microdollars and are used only for the zero-spend simulation.

## Durable arena rehearsal (SQLite, no API)

    PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover -s experiments/launch-audit -p 'test_durable_lane.py' -v

The prototype runs the arena only, plus a synthetic budget-contention slot.
It rejects requests for the paused session-continuity experiment. Both accepted
slot specifications are fixed; the request cannot set a budget or revision.
An independent offline initializer sets the exact grants and global cap.

SQLite serializes writers before checking a slot or the cap. The reservation
and first audit event commit together. Each case must have its own committed
start event before the mock call. A hard exit after that event leaves the
reservation intact: subsequent invocations skip the slot instead of trying to
infer whether the call ran. Journal errors stop execution. Tests check eight
separate worker processes, two distinct slots under one cap, hard interruption,
normal-write immutability, and journal visibility and failures.

This is evidence about SQLite with concurrent local processes under one intact
database file. It is not a shared production ledger or protection against a
database or filesystem administrator. The process does not call Haiku, change
hosted permissions, or reserve any actual money. A production rollout still
requires independently verifying the same invariants on its authorized protected
launcher and hosted database; no automatic retries of incomplete paid slots.

## PostgreSQL reservation rehearsal (disposable loopback only)

The PostgreSQL reference serializes reservations on the single budget row;
a reservation, its budget deduction, and its initial audit event all commit
together. The fixture accepts two synthetic grants sharing one cap and has
no credentialed workflow or model adapter. It is not a Supabase migration.

On a freshly initialized PostgreSQL cluster bound only to 127.0.0.1, create
the database `veritas_disposable_lab` as the local OS role. In that database
only, configure the guard:

    CREATE TABLE public.veritas_disposable_lab_guard (marker text);
    INSERT INTO public.veritas_disposable_lab_guard VALUES ('local-only');

    python3 experiments/launch-audit/pg-rehearsal.py /path/to/psql 25436

The runner uses separate psql connections and a fresh random test schema,
then drops only that schema. It refuses to run without the explicit marker
and ignores inherited PostgreSQL connection/credential variables. Tested on
PostgreSQL 17.12. This demonstrates transaction behavior, not production
role grants, remote crash recovery, a hosted migration, or a paid launch.

### Arena runner against disposable PostgreSQL (no provider)

The rehearsal imports the unmodified `pilot()` from the exact published arena
source tree at `0f6e38438b43e7e13563bc3320a1c3d5191fbfd7`. Use a clean
detached checkout of that revision, and start an empty loopback-only PostgreSQL
instance with database `veritas_disposable_lab` and the guard table described
above. Run from this repository:

    node experiments/launch-audit/arena-pg.mjs /path/to/psql PORT LAB_USER /path/to/pinned-checkout

It exercises the real arena runner via its injection points, not the hosted
entry point. A child Node process has a mock provider and no inherited
credentials; separate PostgreSQL connections commit a start and then check it
before recording the mock dispatch. The mock always chooses the first
schema-allowed answer, not the answer key. Neither the mock responses nor the
fake token counts are model data.

Observed with PostgreSQL 17.12:

- All 48 count preflights finished before the 48 answer requests. Every mock
  dispatch saw a committed start record; all 96 mock requests had a recorded
  result. A fresh process with the same slot made zero additional calls.
- Forced process exit after 24 model results left 25 starts/dispatches, 24
  results, and no success summary. The in-flight case was still visible.
  Replaying the same slot again sent nothing; there was no automatic retry.
- A database constraint rejecting the first answer-request start resulted in
  zero answer dispatches. Preflights had already completed.

This verifies a local integration, not the hosted launcher. The pinned arena
runner's live transport currently sends before appending the case result; the
offline adapter adds the separate pre-dispatch write. In hosted Supabase, the
existing case-event key allows one row per run/case/condition/stage, and its
statuses are scored, invalid, or request_failed, not a separate durable start.
The arena slot has no matching hosted budget grant as of this check. On GitHub,
the main workflow binds to the protected exact arena tag and attempt 1; that
tag does not exist. No deployment configuration, grants, or hosted schema
were changed. A protected launch path with separate durable starts and a
budget grant still needs validating before any paid run.
