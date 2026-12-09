"""Normalize and persist only the pilot's decisions and aggregate."""
import json
import os
import re
from pathlib import Path
import sys

ROOT = Path(os.environ["RUNNER_TEMP"]) / "veritas-pinned-logger"
sys.path.insert(0, str(ROOT / "experiments" / "experiment-log"))
sys.path.insert(0, str(ROOT / "experiments" / "haiku-fixed"))
from case_events import CaseWriter
from write import connection, record, psql, SQL, PROBE
from budget_base import SQL as RESERVE, PROBE as RESERVE_PROBE

SLOT = 'luna-haiku-scarcity-v1'
CAP = 64512
MODEL = 'claude-haiku-4-5-20251001'

DISPATCH = r"""
\getenv entry ARENA_DISPATCH_ROW
insert into veritas_experiments.haiku_dispatch_starts
  (slot, run_id, run_attempt, request_sha, case_id, kind)
select slot, run_id, run_attempt, request_sha, case_id, kind
from jsonb_to_record(:'entry'::jsonb) as row(
  slot text, run_id bigint, run_attempt integer, request_sha text, case_id text, kind text)
on conflict do nothing;
"""

DISPATCH_PROBE = """
select (current_user = 'veritas_experiment_writer'
  and has_column_privilege(current_user,'veritas_experiments.haiku_dispatch_starts','case_id','insert')
  and not has_any_column_privilege(current_user,'veritas_experiments.haiku_dispatch_starts','SELECT,UPDATE')
  and not has_table_privilege(current_user,'veritas_experiments.haiku_dispatch_starts','DELETE,TRUNCATE')
  and (select relrowsecurity from pg_class where oid='veritas_experiments.haiku_dispatch_starts'::regclass)
)::text;
"""

def dispatch_row(d):
    run = os.environ.get('GITHUB_RUN_ID', '')
    sha = os.environ.get('GITHUB_SHA', '')
    if (set(d) != {'case_id', 'kind'} or not isinstance(d['case_id'], str)
            or not re.fullmatch(r'[a-z0-9][a-z0-9_-]{0,47}', d['case_id'])
            or d['kind'] not in ('count', 'message')
            or not re.fullmatch(r'[1-9][0-9]{0,17}', run)
            or not re.fullmatch(r'[a-f0-9]{40}', sha)):
        raise ValueError('invalid dispatch record')
    return json.dumps(dict(slot=SLOT, run_id=int(run), run_attempt=1,
                           request_sha=sha, case_id=d['case_id'], kind=d['kind']))

def run():
    assert os.environ.get('GITHUB_ACTIONS') == 'true'
    assert os.environ.get('GITHUB_REF') == 'refs/tags/' + SLOT
    assert os.environ.get('GITHUB_REF_PROTECTED') == 'true'
    assert os.environ.get('GITHUB_RUN_ATTEMPT') == '1'
    job = json.load(sys.stdin)
    command, d = job['command'], job['data']
    journal = CaseWriter()
    db = connection(os.environ.get('EXPERIMENT_LOG_DSN', ''))
    if command == 'reserve':
        assert d == {'cap': CAP}
        assert psql(PROBE, db) == 'true'
        assert psql(RESERVE_PROBE, db) == 'true'
        journal.probe()
        assert psql(DISPATCH_PROBE, db) == 'true'
        row = dict(slot=SLOT, limit_microusd=CAP, estimate_microusd=CAP,
                   run_id=int(os.environ['GITHUB_RUN_ID']), run_attempt=1,
                   request_sha=os.environ['GITHUB_SHA'])
        assert psql(RESERVE, dict(db, HAiKU_SMOKE_ROW=json.dumps(row))) == 'INSERT 0 1'
        assert journal.append(SLOT+'-preflight','scarcity','permission','reserved','reserved','scored')
    elif command == 'dispatch':
        assert psql(DISPATCH, dict(db, ARENA_DISPATCH_ROW=dispatch_row(d))) == 'INSERT 0 1'
    elif command == 'event':
        c = d['c']
        expected='|'.join(c['expected']).lower()
        answer=d.get('answer')
        status='scored' if answer is not None else 'invalid' if d.get('invalid') else 'request_failed'
        assert journal.append(c['id'],c['group'],d['stage'],expected,
                              answer.lower() if answer is not None else None,status,d.get('reason'))
    elif command == 'summary':
        status = d.pop('status')
        assert psql(SQL,dict(db,EXPERIMENT_LOG_ROW=record(SLOT,MODEL,status,d)))=='INSERT 0 1'
    else:
        raise ValueError('unknown journal command')
    print('accepted')

if __name__ == '__main__':
    try: run()
    except Exception: sys.exit('Scarcity journal rejected this step.')
