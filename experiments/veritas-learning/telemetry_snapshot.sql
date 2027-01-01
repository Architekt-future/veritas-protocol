-- Read-only aggregate; never return text, URLs, input hashes, row/user IDs or errors.
-- This is an observation queue signal, not supervised labels.
WITH requests AS (
    SELECT kind, status, count(*) AS n FROM public.request_log
    WHERE created_at >= now() - interval '7 days' GROUP BY kind, status ORDER BY kind, status
), triggers AS (
    SELECT count(*) AS recent_rows,
      count(*) FILTER (WHERE triggered_count > 0) AS module_signal_rows,
      count(*) FILTER (WHERE triggered_count IS NULL) AS missing_result_count,
      count(*) FILTER (WHERE word_count IS NULL) AS unknown_length_rows
    FROM public.trigger_log WHERE created_at >= now() - interval '7 days'
), witness AS (
    SELECT count(*) AS recent_rows,
      count(*) FILTER (WHERE override_fired IS TRUE) AS guard_override_rows,
      count(*) FILTER (WHERE regex_signal_agrees IS FALSE) AS disagreement_rows,
      count(*) FILTER (WHERE regex_signal_agrees IS NULL) AS unknown_agreement_rows
    FROM public.witness_log WHERE created_at >= now() - interval '7 days'
)
SELECT (SELECT coalesce(jsonb_agg(to_jsonb(requests)), '[]'::jsonb) FROM requests) AS request_counts,
       (SELECT to_jsonb(triggers) FROM triggers) AS trigger_counts,
       (SELECT to_jsonb(witness) FROM witness) AS witness_counts;
