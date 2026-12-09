"""Integration check; run only against a fresh disposable loopback database."""
import ast
from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parent
SAFE_ENV = {k: v for k, v in os.environ.items() if not k.startswith('PG')}
SAFE_ENV.update(PGHOST='127.0.0.1', PGPORT='55437', PGDATABASE='veritas_dispatch_lab',
                PGUSER='agent', PGPASSWORD='', PGSSLMODE='disable')
SAFE_ENV.pop('ANTHROPIC_API_KEY', None)
SAFE_ENV.pop('EXPERIMENT_LOG_DSN', None)

def invoke(sql, entry=None):
    env = SAFE_ENV.copy()
    if entry is not None:
        env['ARENA_DISPATCH_ROW'] = json.dumps(entry)
    return subprocess.run(['psql','-XAt','--no-password','-v','ON_ERROR_STOP=1','-f','-'],
                          input=sql, env=env, text=True, capture_output=True, timeout=15)

def run(sql, entry=None):
    p = invoke(sql, entry)
    if p.returncode:
        raise RuntimeError(p.stderr)
    return p.stdout.strip().splitlines()[-1:]

def main():
    if run("SELECT v FROM public.veritas_dispatch_lab_guard;") != ['disposable-only']:
        raise RuntimeError("Not the disposable test database")
    run("""
    CREATE SCHEMA veritas_experiments;
    CREATE ROLE anon; CREATE ROLE authenticated; CREATE ROLE service_role;
    CREATE ROLE veritas_experiment_writer;
    GRANT USAGE ON SCHEMA veritas_experiments TO veritas_experiment_writer;
    CREATE TABLE veritas_experiments.haiku_budget_claims (
      slot text PRIMARY KEY, run_id bigint NOT NULL, run_attempt integer NOT NULL,
      request_sha text NOT NULL);
    INSERT INTO veritas_experiments.haiku_budget_claims VALUES
    ('luna-haiku-scarcity-v1', 17, 1, repeat('a',40));
    """)
    run((ROOT/'dispatch-schema.sql').read_text())
    assignments = ast.parse((ROOT/'journal.py').read_text()).body
    values = {a.targets[0].id:ast.literal_eval(a.value) for a in assignments
              if isinstance(a, ast.Assign) and isinstance(a.targets[0],ast.Name)
              and a.targets[0].id in {'DISPATCH','DISPATCH_PROBE'}}
    role = 'SET ROLE veritas_experiment_writer;\n'
    assert run(role+values['DISPATCH_PROBE']) == ['true']
    row = dict(slot='luna-haiku-scarcity-v1',run_id=17,run_attempt=1,request_sha='a'*40,
               case_id='case-1',kind='message')
    with ThreadPoolExecutor(max_workers=8) as pool:
        results = list(pool.map(lambda _:run(role+values['DISPATCH'],row),range(8)))
    assert results.count(['INSERT 0 1']) == 1
    assert results.count(['INSERT 0 0']) == 7
    assert run("SELECT count(*) FROM veritas_experiments.haiku_dispatch_starts;") == ['1']
    assert invoke(role+values['DISPATCH'],dict(row,case_id='case-2',run_id=18)).returncode
    assert invoke(role+'SELECT * FROM veritas_experiments.haiku_dispatch_starts;').returncode
    print('PASS: exact writer SQL, durable insert, seven duplicates blocked, wrong claim blocked, read blocked.')

if __name__ == '__main__':
    main()
