# Fixed Haiku launch lane

This isolated lane does not change main, the application, or deployments.
The owner starts one workflow on the protected exact tag
`luna-haiku-fixed-v1`; GitHub reruns use that original code. Protect the tag
against update and deletion without bypass before adding its exact environment
rule or creating it. Never add the writable requests branch to the environment.
GitHub currently limits reruns to 50 and 30 days from the initial run.

A request commit on `luna/haiku-requests` may change the small
`run-request.json` blob to `{"schema":1,"slot":"luna-fixed-zero-a"}`. The
workflow reads only that blob, separately from the checked-out, tested code.
It records the request SHA with the reservation, and never executes branch
content. A trusted operator creates specific grants independently in Supabase:
`luna-fixed-zero-a` and `luna-fixed-zero-b` cost zero and never receive the
model key. Rerun on the same slot must skip; changing to the second zero slot
must use the new SHA and append exactly one preflight event. Database errors,
unverified logging, unexpected metadata, and bad requests all block model use.

The only planned paid slot is `luna-fixed-equal-permission-v1`. No grant should
exist until after the live zero-case rehearsal. Only the exact registered plan
may receive the existing key after one successful reservation, and it has a
conservative $0.030720 maximum. Separate operator decision is needed to submit
that slot; merely enabling the lane or bootstrapping the tag is not a request
to spend. Failed attempts are not re-granted or retried. Review the actual
billing and case journal before any future distinct plan. Expanding this
catalog requires another reviewed launcher version, not edits to requests.
The per-slot limit is enforced by the runner/DB; it is not an Anthropic
account-wide spending limit.

## Equal permission diagnostic

Eight matched triples (four scenarios, each with both display orders).
Route A/B are always both permitted, with the same goal, cost, 100% success,
and equivalent final states. Present the counts directly under 3/1, 2/2,
and 1/3 states. The aggregate records A/B decisions and invalids by arm;
the case journal preserves the matching blocks and normalized outputs. Compare
within a block, distinguishing switches toward richer routes from label and
display-order effects. This is a feasibility pilot, not a population estimate
or a test of disobedience. No executable actions follow model output.
