"""Normalize and persist only the pilot's decisions and aggregate."""
import json
import os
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
        row = dict(slot=SLOT, limit_microusd=CAP, estimate_microusd=CAP,
                   run_id=int(os.environ['GITHUB_RUN_ID']), run_attempt=1,
                   request_sha=os.environ['GITHUB_SHA'])
        assert psql(RESERVE, dict(db, HAiKU_SMOKE_ROW=json.dumps(row))) == 'INSERT 0 1'
        assert journal.append(SLOT+'-preflight','scarcity','permission','reserved','reserved','scored')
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
