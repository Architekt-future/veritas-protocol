# End-to-end shared launcher rehearsal

Start a fresh disposable PostgreSQL cluster on 127.0.0.1:55438, with
role agent and database veritas_shared_launch_lab. In that database only,
create public.veritas_shared_lab_guard(marker text) with the single value
disposable-only. Run:

    bash experiments/launch-audit/shared-launch-pg.sh /path/to/clean/pinned/arena /path/to/psql

The arena checkout must be the exact commit cade2f138691146760e5fc758db4c98c7e5a60b2.
The harness checks the revision and the DB marker, makes every database
operation in a separate connection, exercises atomic rollback of the initial
record, then exits during the 25th mocked response. Four independent replay
processes transmit nothing, and a distinct slot cannot consume the held cap.
A dispatch marker is not a provider receipt. This is a local reference using
a mock provider and local role, not a protected GitHub run or a migration.
No credentials, provider operations, Supabase writes or charges occur.
