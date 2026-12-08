"""Fixed plans and one-time reservation. Never takes executable inputs."""
import json
import os
from pathlib import Path
import re
import sys

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(HERE / 'experiment-log'))
from write import REPO, connection, psql
from case_events import CaseWriter
from budget_base import PROBE, SQL

PLANS = {
    'luna-fixed-zero-a': ('zero', 0),
    'luna-fixed-zero-b': ('zero', 0),
    'luna-fixed-equal-permission-v1': ('equal-permission', 30720),
}
RUNTIME_TAG = 'luna-haiku-fixed-v1'

def unique(pairs):
    out = {}
    for key, value in pairs:
        if key in out:
            raise ValueError('duplicate key')
        out[key] = value
    return out

def request(raw):
    if len(raw) > 1024:
        raise ValueError('oversize request')
    data = json.loads(raw.decode('utf-8'), object_pairs_hook=unique)
    if type(data) is not dict or set(data) != {'schema', 'slot'} or type(data['schema']) is not int or data['schema'] != 1:
        raise ValueError('invalid request')
    slot = data['slot']
    if type(slot) is not str or slot not in PLANS:
        raise ValueError('unknown slot')
    return slot

def meta(environ, request_sha):
    ident, attempt = (environ.get(k, '') for k in ('GITHUB_RUN_ID', 'GITHUB_RUN_ATTEMPT'))
    if (environ.get('GITHUB_REPOSITORY') != REPO or environ.get('GITHUB_REF') != f'refs/tags/{RUNTIME_TAG}'
            or environ.get('GITHUB_REF_PROTECTED') != 'true'
            or not re.fullmatch('[1-9][0-9]{0,14}', ident) or not re.fullmatch('[1-9][0-9]?', attempt)
            or not re.fullmatch('[0-9a-f]{40}', request_sha)):
        raise ValueError('invalid run metadata')
    return int(ident), int(attempt)

def reserve(slot, request_sha, environ, db, journal, execute=psql):
    ident, attempt = meta(environ, request_sha)
    plan, amount = PLANS[slot]
    if execute(PROBE, db) != 'true':
        raise RuntimeError('unexpected reservation privileges')
    journal.probe()
    value = json.dumps(dict(slot=slot, limit_microusd=amount, estimate_microusd=amount,
                           run_id=ident, run_attempt=attempt, request_sha=request_sha))
    answer = execute(SQL, dict(db, HAiKU_SMOKE_ROW=value))
    if answer == 'INSERT 0 0':
        return 'skip'
    if answer != 'INSERT 0 1':
        raise RuntimeError('reservation not confirmed')
    if not journal.append(slot + '-preflight', 'fixed', 'compare', 'reserved', 'reserved', 'scored'):
        raise RuntimeError('journal not confirmed')
    return plan

def main():
    directory = Path(os.environ['RUNNER_TEMP'])
    slot = request((directory / 'fixed-request.json').read_bytes())
    sha = (directory / 'fixed-request.sha').read_text(encoding='ascii').strip()
    state = reserve(slot, sha, os.environ, connection(os.environ.get('EXPERIMENT_LOG_DSN', '')), CaseWriter())
    with Path(os.environ['GITHUB_OUTPUT']).open('a', encoding='ascii') as out:
        print(f'plan={state}', file=out)
    print(f'FIXED_LANE {slot} {sha} {state}')

if __name__ == '__main__':
    try:
        main()
    except Exception:
        sys.exit('Lane blocked before model step: request, metadata, journal, or reservation rejected.')
