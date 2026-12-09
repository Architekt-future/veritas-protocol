# Shared launcher: release boundary (offline)
 
One protected executor owns the approved scenario-to-revision catalogue and
the provider credential. A request can select an existing scenario only.
Prompts, code, the verified model, and the maximum spend come from the release,
never the request branch. The current rehearsal admits only the pinned arena;
session continuity remains paused.
 
## Production acceptance (not enabled by this branch)
 
1. Protect the executor ref and deployment environment independently of
   request authors and research merges. The executor credential must never be
   exposed to request code or CI. A catalogue change that could expose a
   credential is a controller release and requires independent review; a
   researcher cannot self-approve it or bypass it with a green check.
2. Keep the financial mandate on a separately restricted database role.
   A transaction must validate release, scenario, and ceiling against that
   mandate and commit its one-use claim and initial audit record atomically.
   Outstanding reservations count against the global ceiling. Reconcile
   measured spend against reservations without permitting negative spend
   or automatic releases for interrupted runs.
3. Before each outbound operation, commit a unique dispatch marker tied to
   the exact claim; persist a result or failure separately. A start without
   a result proves only authorized intent. Treat uncertainty as potentially
   spent and do not retry automatically.
4. Before first paid use, run an exact protected no-provider smoke:
   verify the credential identity and scoped grants without exposing secrets,
   then test rejected scenario, altered revision, duplicate claim, competing
   claims under one cap, failed journal and partial run. Verify protected
   release provenance and independently read back the ledger.
 
The branch workflow uses a fresh detached checkout of the exact reviewed
arena, a simulated journal and a mock provider. It demonstrates admission
and ordering, not a hosted budget transaction or live protection. It uses
no deployment environment, no non-default token rights, no key, and no
hosted database writes.
