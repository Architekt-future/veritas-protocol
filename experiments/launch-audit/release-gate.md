# Review boundary for a shared launcher (candidate only)

The rehearsal admits a canonical scenario ID, not arbitrary source, a ref,
a model or a budget. A separate reviewer signs the exact controller SHA,
arena SHA, repository, protected ref, environment, scenario, maximum spend
and expiry. In deployment, the reviewer and the trust source must be
controlled independently of the executor and the request author. A green
CI run is evidence for review, not authority to sign or access a secret.

The reviewed controller release must match the runtime identity and the
checked-out arena must match the reviewed SHA before a budget operation.
Independent mandate and atomic budget checks remain separate. A reviewed
release does not authorize batch replays or rehabilitate an incomplete
reservation. The paused session-continuity scenario stays unreachable.

This branch does not configure a trusted key, an authoritative trust store or
an actual protected host. Unit tests use disposable test keys only. The
workflow below has no environment, credentials, hosting changes or provider
transport. Before real use: designate the independent owner of the release
key and revocation list, bind the protected ref, rehearse the exact path
with no provider, and verify database roles and the ledger separately.
