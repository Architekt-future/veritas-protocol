#!/usr/bin/env bash
# Requires a disposable PostgreSQL cluster bound only to port 55438 on loopback.
set -euo pipefail
arena=$1
psql=$2
[[ -z "${ANTHROPIC_API_KEY:-}" && -z "${EXPERIMENT_LOG_DSN:-}" ]]
root=$(cd "$(dirname "$0")" && pwd)
db=veritas_shared_launch_lab
sql() { env -i PATH="$PATH" LD_LIBRARY_PATH="${LD_LIBRARY_PATH:-}" "$psql" -XAt -w -v ON_ERROR_STOP=1 -h 127.0.0.1 -p 55438 -U agent -d "$db" "$@"; }
guard() { [[ "$(sql -c 'SELECT marker FROM public.veritas_shared_lab_guard;')" == disposable-only ]]; }
guard
sql -f "$root/shared-launch-pg.sql" >/dev/null
run() { ARENA_REHEARSAL_FAULT="$1" node "$root/shared-launch-pg.mjs" "$arena" "$psql"; }
pin=cade2f138691146760e5fc758db4c98c7e5a60b2
# Force the initial journal insert to fail after the cap update in the same transaction.
guard
sql -c "ALTER TABLE rehearsal.events ADD CONSTRAINT reject_claim CHECK(kind <> 'claim');" >/dev/null
if sql -c "SELECT rehearsal.reserve('scarcity-arena-v1','$pin',64512);" >/dev/null 2>&1; then exit 1; fi
[[ "$(sql -c 'SELECT remaining FROM rehearsal.budget;')" == 64512 ]]
[[ "$(sql -c 'SELECT count(*) FROM rehearsal.claims;')" == 0 ]]
sql -c 'ALTER TABLE rehearsal.events DROP CONSTRAINT reject_claim;' >/dev/null
# Crash with a committed dispatch marker and retry from independent processes.
set +e
run exit
exit_code=$?
set -e
[[ "$exit_code" == 86 ]]
[[ "$(sql -c "SELECT count(*) FROM rehearsal.events WHERE kind='message';")" == 25 ]]
[[ "$(sql -c "SELECT count(*) FROM rehearsal.events WHERE kind='result' AND case_id NOT LIKE '%-count';")" == 24 ]]
[[ "$(sql -c "SELECT count(*) FROM rehearsal.events WHERE kind='summary';")" == 0 ]]
check_dir=$(mktemp -d)
for i in 1 2 3 4; do run none >"$check_dir/$i" & done
wait
for i in 1 2 3 4; do [[ "$(cat "$check_dir/$i")" == '{"state":"duplicate","calls":0}' ]]; done
[[ "$(sql -c "SELECT count(*) FROM rehearsal.events WHERE kind='message';")" == 25 ]]
[[ "$(sql -c "SELECT rehearsal.reserve('contention-control','$pin',64512);")" == exceeds_cap ]]
[[ "$(sql -c 'SELECT remaining FROM rehearsal.budget;')" == 0 ]]
echo 'PASS: rollback, crash after 25th marker, 24 model results retained, zero sends across four replays, competing slot refused'
