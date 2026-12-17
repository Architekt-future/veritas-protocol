#!/usr/bin/env bash
# Run only on an approved disposable Linux runner; no provider credentials needed.
set -euo pipefail
[[ $# == 3 ]] || { echo "usage: bash split-stand.sh PINNED_ARENA WRONG_ARENA PG17_BINDIR" >&2; exit 64; }
[[ -z "${ANTHROPIC_API_KEY:-}" && -z "${EXPERIMENT_LOG_DSN:-}" ]] || exit 64
here=$(cd -- "$(dirname -- "$0")" && pwd)
arena=$(realpath -- "$1")
wrong=$(realpath -- "$2")
bin=$(realpath -- "$3")
for tool in initdb postgres pg_ctl psql; do
  [[ -x "$bin/$tool" ]] || { echo "missing PostgreSQL binary: $tool" >&2; exit 69; }
done
[[ "$("$bin/postgres" --version)" =~ PostgreSQL\)\ 17([.]|$) ]] || { echo "requires PostgreSQL 17" >&2; exit 69; }
python3 -c 'import socket; socket.socket(socket.AF_UNIX, socket.SOCK_STREAM).close()' ||
  { echo "runner does not permit Unix stream sockets" >&2; exit 69; }
[[ "$(id -u)" != 0 ]] || { echo "requires an unprivileged user" >&2; exit 69; }
umask 077
audit=${VERITAS_UID_AUDIT_DIR:-}
if [[ -n "$audit" ]]; then
  [[ "$audit" == /run/veritas-uid-audit ]]
  lab="$audit/private/lab"
  mkdir -m 700 -- "$lab"
else
  lab=$(mktemp -d /tmp/veritas-pg.XXXXXXXX)
fi
cleanup() {
  "$bin/pg_ctl" -D "$lab/db" -m fast -w stop >/dev/null 2>&1 || true
  rm -rf -- "$lab"
}
trap cleanup EXIT
mkdir -m 700 -- "$lab/socket"
"$bin/initdb" -D "$lab/db" -U agent -A trust --no-locale --encoding=UTF8 >/dev/null
"$bin/pg_ctl" -D "$lab/db" -l "$lab/pg.log" -w -o "-c listen_addresses= -k $lab/socket -p 55438" start >/dev/null
sql() {
  env -i PATH="$PATH" LD_LIBRARY_PATH="${LD_LIBRARY_PATH:-}" "$bin/psql"     -h "$lab/socket" -p 55438 -U agent -Xw -v ON_ERROR_STOP=1 "$@"
}
sql -d postgres -c 'CREATE DATABASE veritas_shared_launch_lab;' >/dev/null
sql -d veritas_shared_launch_lab -c "CREATE TABLE public.veritas_shared_lab_guard(marker text); INSERT INTO public.veritas_shared_lab_guard VALUES ('disposable-only');" >/dev/null
env -i PATH="$PATH" LD_LIBRARY_PATH="${LD_LIBRARY_PATH:-}" VERITAS_REHEARSAL_PGSOCKET="$lab/socket" \
  VERITAS_UID_AUDIT_DIR="$audit" VERITAS_REQUESTER_UID="${VERITAS_REQUESTER_UID:-}" node "$here/split-rehearsal.test.mjs" "$arena" "$bin/psql" "$wrong"
