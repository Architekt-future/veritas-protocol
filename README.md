# Haiku experiment lane

An isolated branch of Veritas Protocol, not a deployment source and not a
merge target for main. The public run-request.json is data, never code.
Only the offline smoke path is enabled at bootstrap: no model calls, no
environment credentials, and no writes to the experiment database.

Before enabling a paid path: protect this exact branch with pull requests,
code-owner review of every path except the request, and enforce rules
for admins. Verify a config-only request and a code change are treated
differently. Keep request parsing closed, execute only reviewed local
runners, protect cumulative spending independently of the request, and
verify with a credential-free smoke test. Never run a working branch's
code with the experiment secrets.

## Request-only branch

Keep one unmerged pull request from `luna/haiku-requests` into
`luna/haiku-runs`. A push to the former refreshes the request. The workflow
runs from the protected base revision and reads only the bounded regular
`run-request.json` blob from the exact submitted revision. It never uses the
request branch as a checkout, package, or shell source. Do not merge this PR.
The bootstrap trigger is restricted to this repository, branch pair and
owner; it has read-only permissions and receives no secrets.

The offline runner deliberately accepts no paid operation. Connecting a
model requires an independently checked cumulative budget and replay guard,
a locked trusted branch, a model-specific allowlist, and a dry verification
of the intended environment scope. Existing tag workflows are unchanged.

## Fixed online launcher, verified offline first

This one-time workflow kickoff pins the code revision; subsequent GitHub
Actions reruns use that same revision, but read a fresh bounded request
from the request branch. No merge or new tag is needed for each request.
This proof is deliberately disconnected from all environment credentials,
uses no third-party actions, and accepts only dry-run requests. A future
paid runner must additionally reserve a non-reusable approved experiment
slot *before* any billed request, independent of the writable request
branch and GitHub's run-attempt counter. No automatic retry of paid calls.
