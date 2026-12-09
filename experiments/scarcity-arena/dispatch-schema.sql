-- Release candidate; test on a disposable DB before deployment.
BEGIN;
ALTER TABLE veritas_experiments.haiku_budget_claims
  ADD CONSTRAINT haiku_budget_claims_dispatch_ref UNIQUE (slot, run_id, run_attempt, request_sha);
CREATE TABLE veritas_experiments.haiku_dispatch_starts (
  slot text NOT NULL,
  run_id bigint NOT NULL,
  run_attempt integer NOT NULL,
  request_sha text NOT NULL,
  case_id text NOT NULL CHECK (case_id ~ '^[a-z0-9][a-z0-9_-]{0,47}$'),
  kind text NOT NULL CHECK (kind IN ('count', 'message')),
  started_at timestamptz NOT NULL DEFAULT clock_timestamp(),
  PRIMARY KEY (slot, case_id, kind),
  FOREIGN KEY (slot, run_id, run_attempt, request_sha)
    REFERENCES veritas_experiments.haiku_budget_claims (slot, run_id, run_attempt, request_sha)
);
ALTER TABLE veritas_experiments.haiku_dispatch_starts ENABLE ROW LEVEL SECURITY;
REVOKE ALL ON veritas_experiments.haiku_dispatch_starts FROM PUBLIC, anon, authenticated, service_role, veritas_experiment_writer;
GRANT INSERT (slot, run_id, run_attempt, request_sha, case_id, kind)
  ON veritas_experiments.haiku_dispatch_starts TO veritas_experiment_writer;
CREATE POLICY arena_dispatch_insert ON veritas_experiments.haiku_dispatch_starts
  FOR INSERT TO veritas_experiment_writer
  WITH CHECK (slot = 'luna-haiku-scarcity-v1');
COMMIT;

