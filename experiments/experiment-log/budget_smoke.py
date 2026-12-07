"""One zero-cost smoke slot. Deliberately has no model or external request code."""
from concurrent.futures import ThreadPoolExecutor
import json
import os
import re
from threading import Barrier

from write import REPO, connection, psql

SLOT = 'luna-zero-budget-smoke-v1'
SQL = r"""
\getenv entry HAiKU_SMOKE_ROW
insert into veritas_experiments.haiku_budget_claims
  (slot, limit_microusd, estimate_microusd, run_id, run_attempt, request_sha)
select slot, limit_microusd, estimate_microusd, run_id, run_attempt, request_sha
from jsonb_to_record(:'entry'::jsonb) as row(
  slot text, limit_microusd integer, estimate_microusd integer,
  run_id bigint, run_attempt integer, request_sha text)
on conflict do nothing;
"""
PROBE = """
select (current_user = 'veritas_experiment_writer'
  and has_column_privilege(current_user,'veritas_experiments.haiku_budget_claims','run_id','insert')
  and not has_any_column_privilege(current_user,'veritas_experiments.haiku_budget_claims','SELECT,UPDATE')
  and not has_table_privilege(current_user,'veritas_experiments.haiku_budget_claims','DELETE,TRUNCATE')
  and not has_any_column_privilege(current_user,'veritas_experiments.haiku_budget_grants','INSERT,UPDATE')
  and not has_table_privilege(current_user,'veritas_experiments.haiku_budget_grants','DELETE,TRUNCATE')
)::text;
"""


def row(meta):
    ident, attempt, sha = (meta.get(k, '') for k in ('GITHUB_RUN_ID', 'GITHUB_RUN_ATTEMPT', 'GITHUB_SHA'))
    if (meta.get('GITHUB_REPOSITORY') != REPO or not re.fullmatch('[1-9][0-9]{0,17}', ident)
            or not re.fullmatch('[1-9][0-9]{0,7}', attempt) or not re.fullmatch('[0-9a-f]{40}', sha)):
        raise ValueError('Invalid smoke metadata.')
    return json.dumps(dict(slot=SLOT, limit_microusd=0, estimate_microusd=0,
                           run_id=int(ident), run_attempt=int(attempt), request_sha=sha))


def check(meta, env, execute=psql):
    value = row(meta)
    if execute(PROBE, env) != 'true':
        raise RuntimeError('Unexpected role permissions.')
    barrier = Barrier(2)

    def try_claim():
        barrier.wait(timeout=5)
        return execute(SQL, dict(env, HAiKU_SMOKE_ROW=value))

    with ThreadPoolExecutor(max_workers=2) as threads:
        first = threads.submit(try_claim)
        second = threads.submit(try_claim)
        outcomes = sorted([first.result(), second.result()])
    expected = ['INSERT 0 0', 'INSERT 0 1'] if meta['GITHUB_RUN_ATTEMPT'] == '1' else ['INSERT 0 0'] * 2
    if outcomes != expected:
        raise RuntimeError('Unexpected one-time reservation outcomes.')
    return outcomes


if __name__ == '__main__':
    try:
        print('ZERO_BUDGET_CLAIM', os.environ.get('GITHUB_RUN_ATTEMPT'),
              check(os.environ, connection(os.environ.get('EXPERIMENT_LOG_DSN', ''))))
    except Exception:
        raise SystemExit('Budget smoke failed; no paid code is present.') from None
