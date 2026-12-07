"""Append one aggregate to Supabase, never echo credentials or DB diagnostics."""
import argparse
from decimal import Decimal
import json
import os
from pathlib import Path
import re
import subprocess
from urllib.parse import urlsplit, parse_qs, unquote

ROLE='veritas_experiment_writer'
PROJECT='bdqnfmctminweznergna'
HOST='aws-1-eu-central-1.pooler.supabase.com'
CA='/etc/ssl/certs/ca-certificates.crt'  # DSN marker for older credentials
SUPABASE_CA=Path(__file__).resolve().with_name('supabase-root.crt')
TABLE='veritas_experiments.experiment_runs'
REPO='Architekt-future/veritas-protocol'
STATUSES=('success','failure','cancelled','synthetic')
SQL=r"""
\getenv entry EXPERIMENT_LOG_ROW
insert into veritas_experiments.experiment_runs
    (run_id, experiment, commit_sha, model, status, summary, api_usd)
select run_id, experiment, commit_sha, model, status, summary, api_usd
from jsonb_to_record(:'entry'::jsonb) as entry_data(
    run_id bigint, experiment text, commit_sha text, model text,
    status text, summary jsonb, api_usd numeric)
on conflict do nothing;
"""
PROBE="""
select (current_user = 'veritas_experiment_writer'
  and has_column_privilege(current_user,'veritas_experiments.experiment_runs','run_id','insert')
  and not has_table_privilege(current_user,'veritas_experiments.experiment_runs','SELECT,UPDATE,DELETE,TRUNCATE')
  and not has_any_column_privilege(current_user,'veritas_experiments.experiment_runs','SELECT,UPDATE')
  and not exists (
    select 1 from pg_class c join pg_namespace n on n.oid=c.relnamespace
    where n.nspname='public' and c.relkind in ('r','p','v','m','f')
      and (has_table_privilege(current_user,c.oid,'SELECT,INSERT,UPDATE,DELETE,TRUNCATE')
      or has_any_column_privilege(current_user,c.oid,'SELECT,INSERT,UPDATE'))))::text;
"""

def connection(dsn):
    u=urlsplit(dsn)
    query=parse_qs(u.query)
    if (u.scheme!='postgresql' or u.hostname!=HOST or u.port!=5432 or
            u.path!='/postgres' or u.username!=f'{ROLE}.{PROJECT}' or
            not u.password or u.fragment or query.get('sslmode')!=['verify-full']
            or query.get('sslrootcert')!=[CA]):
        raise ValueError('Refused missing or unsafe logger connection settings.')
    # Do not put credentials in the process command line; discard inherited PG settings.
    env={k:v for k,v in os.environ.items() if not k.startswith('PG')
         and k not in ('EXPERIMENT_LOG_DSN','ANTHROPIC_API_KEY')}
    return {**env,'PGHOST':HOST,'PGPORT':'5432','PGDATABASE':'postgres',
            'PGUSER':u.username,'PGPASSWORD':unquote(u.password),
            'PGSSLMODE':'verify-full','PGSSLROOTCERT':str(SUPABASE_CA),'PGGSSENCMODE':'disable',
            'PGCONNECT_TIMEOUT':'8'}

def psql(sql, env):
    r=subprocess.run(['psql','-XAt','--no-password','-v','ON_ERROR_STOP=1','-f','-'],
                     input=sql,env=env,text=True,capture_output=True,timeout=18)
    if r.returncode:
        # Only one controlled category, never server text/SQL or DSN.
        err=r.stderr.lower()
        reason=next((x for x,tokens in {
            'certificate':('certificate','ssl error','could not read root'),
            'authentication':('password authentication','tenant or user not found','not permitted to log in'),
            'permission':('permission denied','row-level security'),
            'connectivity':('timed out','could not translate','connection refused'),
        }.items() if any(t in err for t in tokens)), 'database')
        raise RuntimeError(f'Logger write rejected ({reason}); model was not retried.')
    return r.stdout.strip()

def record(experiment, model, status, summary):
    run=os.environ.get('GITHUB_RUN_ID','')
    sha=os.environ.get('GITHUB_SHA','')
    if (os.environ.get('GITHUB_REPOSITORY')!=REPO or not re.fullmatch(r'[1-9][0-9]{0,17}',run)
            or not re.fullmatch(r'[a-f0-9]{40}',sha)
            or not re.fullmatch(r'[a-z0-9][a-z0-9-]{0,63}',experiment)
            or model is not None and not re.fullmatch(r'[a-zA-Z0-9._-]{1,120}',model)
            or status not in STATUSES or not isinstance(summary,dict)):
        raise ValueError('Invalid run metadata.')
    cost=summary.get('api_usd')
    if cost is not None and (type(cost) not in (int,float) or not 0<=Decimal(str(cost))<=100):
        raise ValueError('Invalid cost.')
    out=json.dumps(dict(run_id=int(run),experiment=experiment,commit_sha=sha,model=model,
                        status=status,summary=summary,api_usd=cost),
                   ensure_ascii=True,allow_nan=False,separators=(',',':'))
    if len(out)>29500:
        raise ValueError('Aggregate too large.')
    return out

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--experiment')
    parser.add_argument('--model')
    parser.add_argument('--status',choices=STATUSES)
    parser.add_argument('--summary',type=Path)
    parser.add_argument('--smoke',action='store_true')
    a=parser.parse_args()
    try:
        try:
            env=connection(os.environ.get('EXPERIMENT_LOG_DSN',''))
        except ValueError:
            raise RuntimeError('Missing or unsafe logger connection settings.') from None
        if a.smoke:
            if psql(PROBE,env)!='true':
                raise RuntimeError('Writer privilege check failed.')
            value=record('supabase-smoke',None,'synthetic',{'synthetic':True,'api_usd':0})
            env['EXPERIMENT_LOG_ROW']=value
            if (psql(SQL,env),psql(SQL,env))!=('INSERT 0 1','INSERT 0 0'):
                raise RuntimeError('Insert/duplicate result was not as expected.')
            print('PASS: narrow role; one synthetic row; duplicate ignored; no model call.')
        else:
            if a.status=='success' and not a.summary:
                raise RuntimeError('A successful run requires its aggregate file.')
            summary=json.loads(a.summary.read_text()) if a.summary else {}
            env['EXPERIMENT_LOG_ROW']=record(a.experiment or '',a.model,a.status,summary)
            if psql(SQL,env) not in ('INSERT 0 1','INSERT 0 0'):
                raise RuntimeError('Unexpected write response.')
            print('Aggregate persisted or already logged.')
    except RuntimeError as err:
        parser.exit(1,f'{err}\n')
    except (ValueError,TypeError,ArithmeticError,OSError,subprocess.TimeoutExpired):
        parser.exit(1,'Logger failed validation or timed out; no model retry.\n')

if __name__=='__main__':
    main()
