"""Fixed INSERT-only reservation SQL, exercised on Supabase."""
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
