# Offline separate-executor rehearsal

Only the canonical one-field scenario request crosses the requester boundary. A
separate process supplies its own test trust root, release review, clock, fixed
checkout and local database connection. It checks the exact arena revision and
compares every file in the arena directory with the corresponding Git blob before
importing the pinned runner. Each transport call follows a committed dispatch
marker. A separate mock receiver appends and flushes its receipt from its own
input; it never queries the sender's journal.

Run from a disposable checkout with Node 24 and a fresh disposable loopback
PostgreSQL 17 cluster on port 55438. Create database
`veritas_shared_launch_lab` as local role `agent` with
`public.veritas_shared_lab_guard(marker text)` containing only `disposable-only`.
The harness recreates its own `rehearsal` schema. Pass the pinned arena checkout
(cade2f138691146760e5fc758db4c98c7e5a60b2), the local psql executable and a
separate checkout of a different SHA for the rejection control:

```sh
node experiments/launch-audit/split-rehearsal.test.mjs \
  /path/to/disposable-pinned-arena /path/to/psql /path/to/other-checkout
```

The harness checks:

- Unknown and unapproved plans, extra or duplicate fields, a wrong arena SHA,
  a bad signature and revocation each leave zero reservations, markers or receipts.
- If the claim journal write fails, the whole reservation rolls back. If a
  dispatch marker fails after the claim, nothing reaches the receiver and the
  reservation remains held.
- The allowed run yields 48 count and 48 response mocks, with 96 prior dispatch
  markers; replay sends none.
- The receiver can record one message and withhold the reply. Completion and
  cost then remain unconfirmed in the sender's journal. Four fresh replay
  processes send nothing and a competing slot cannot use the held budget.

This is not a production security boundary. The harness signs its own fixture;
the processes use the same OS identity, and the checkout is assumed not to
change between inspection and import. The single-use slot is only a local
fixture. The mock receiver does not model provider billing, retries or
idempotency. No hosted database, deployment, provider requests or secrets are
needed.
