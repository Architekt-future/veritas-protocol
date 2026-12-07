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
