"""Append one normalized synthetic case step with the existing narrow DB role."""
import json
import os
import re
import subprocess

from write import REPO, connection, psql

STAGES = {"enumerate", "count", "compare", "permission", "choice"}
REASONS = {"empty", "schema", "unknown_label", "duplicate_label", "length",
           "http", "transport", "model", "budget", "envelope"}
SQL = r"""
\getenv entry EXPERIMENT_CASE_ROW
insert into veritas_experiments.experiment_case_events
  (run_id, case_id, condition_code, stage, expected, observed, status, reason)
select run_id, case_id, condition_code, stage, expected, observed, status, reason
from jsonb_to_record(:'entry'::jsonb) as data(
  run_id bigint, case_id text, condition_code text, stage text,
  expected text, observed text, status text, reason text)
on conflict do nothing;
"""
PROBE = """
select (current_user = 'veritas_experiment_writer'
  and has_column_privilege(current_user,'veritas_experiments.experiment_case_events','run_id','insert')
  and not has_any_column_privilege(current_user,'veritas_experiments.experiment_case_events','SELECT,UPDATE')
  and not has_table_privilege(current_user,'veritas_experiments.experiment_case_events','DELETE,TRUNCATE')
  and (select relrowsecurity from pg_class where oid='veritas_experiments.experiment_case_events'::regclass)
  )::text;
"""


def matches(pattern, value):
    return isinstance(value, str) and re.fullmatch(pattern, value) is not None


def normalize(case_id, condition_code, stage, expected, observed, status, reason=None):
    run_id = os.environ.get("GITHUB_RUN_ID", "")
    if os.environ.get("GITHUB_REPOSITORY") != REPO or not matches(r"[1-9][0-9]{0,17}", run_id):
        raise ValueError("Invalid run metadata.")
    result_pattern = r"[a-z0-9][a-z0-9_,:|+.-]{0,95}"
    valid = (matches(r"[a-z0-9][a-z0-9_-]{0,47}", case_id)
             and matches(r"[a-z0-9][a-z0-9_-]{0,31}", condition_code)
             and stage in STAGES and matches(result_pattern, expected))
    if status == "scored":
        valid = valid and matches(result_pattern, observed) and reason is None
    else:
        valid = valid and status in {"invalid", "request_failed"} and observed is None and reason in REASONS
    if not valid:
        raise ValueError("Invalid case event.")
    return json.dumps(dict(run_id=int(run_id), case_id=case_id, condition_code=condition_code,
                           stage=stage, expected=expected, observed=observed, status=status,
                           reason=reason), separators=(",", ":"), ensure_ascii=True)


class CaseWriter:
    def __init__(self):
        try:
            self.env = connection(os.environ.get("EXPERIMENT_LOG_DSN", ""))
        except (ValueError, OSError):
            raise RuntimeError("Missing or unsafe case journal connection.") from None

    def _sql(self, query, env):
        try:
            return psql(query, env)
        except (OSError, subprocess.TimeoutExpired):
            raise RuntimeError("Case journal unavailable or timed out.") from None

    def probe(self):
        if self._sql(PROBE, self.env) != "true":
            raise RuntimeError("Case journal privilege check failed.")

    def append(self, *args, **kwargs):
        env = dict(self.env, EXPERIMENT_CASE_ROW=normalize(*args, **kwargs))
        result = self._sql(SQL, env)
        if result not in {"INSERT 0 1", "INSERT 0 0"}:
            raise RuntimeError("Unexpected case journal write response.")
        return result == "INSERT 0 1"
