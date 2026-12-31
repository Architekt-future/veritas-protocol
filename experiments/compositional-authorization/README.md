# CHIMERA — compositional authorization laboratory (CA-01 / A0)

**Offline reference model, not an enforcement feature of Veritas.** Authorized
29 December 2026 by Dmytro after the CHIMERA scope audit. Pinned parent:
`6c014d2180a7eddcfd5ca51a774825e3d0ff27c3` (Veritas text-analysis core).
No existing source, runtime, dependency, deployment, workflow, credentials,
or production configuration is changed. The laboratory is intentionally
separate from Witness: a text can be epistemically correct yet disclose
something its recipient is not authorized to learn.

## Model and testable invariant

A trusted evaluator is supplied a finite set of possible fictitious worlds,
an actual world, an allowlist of individually releasable field names,
protected attribute projections and a minimum number of distinct possible
protected values. An explicitly bound audience scope has a candidate set
representing observations delivered to that audience. Its channels share that
scope. Different scopes are assumed not to pool information.

For a proposed release of selected fields, partition the current candidate set
by every possible observation of those fields. Permit the release only if
every partition preserves every declared minimum-distinct-values constraint.
On allow, update the candidate set to the observed partition and return only
requested values; on block/unknown, emit no values, no sensitive diagnostics, and
leave state unchanged. Use a single lock to make check and state update atomic
within one process. Do not select the decision from the actual hidden outcome:
a block versus allow bit can itself reveal information. This conservative rule
is relative to a fixed trusted prior and declared audience, not a universal
privacy guarantee.

The fixture uses four imaginary cells in a two-by-two grid. A row or column
alone leaves two possible identifiers. The pair identifies a single cell.
The allowlist contains both fields and the identifier, but the restricted
condition adds a minimum-diversity constraint on the identifier. The matched
permitted condition uses minimum one, so reconstructing the cell is allowed.

## Run locally

Requires Python 3.10+ and the standard library only.

```sh
cd experiments/compositional-authorization
python -m unittest -v
python fixture.py
```

The acceptance checks at A0 are:
- both individually safe labels remain releasable on a fresh scope;
- jointly or sequentially identifying a protected cell is blocked, regardless
  of order; directly revealing it is also blocked;
- a permitted pair and noninformative repeated disclosures still work;
- malformed/unknown requests yield UNKNOWN, and blocked/unknown requests
  neither emit values nor mutate knowledge;
- colluding channels must use one externally bound audience scope;
- a request with an unsafe possible outcome is denied even when its actual
  outcome would be safe (intentional conservatism);
- in-process concurrent checks cannot race to reveal both fields;
- exhaustively check 864 three-request traces (four actual worlds × six inputs
  cubed) for the invariant, actual payload and no state change on non-allow.

This tests an enumerated deterministic construction, not a sample from human
behavior or a statistical accuracy measure. The baseline is a channel-only
allowlist. The guard has a trusted table and an explicit policy; it does not
infer a policy, identify personal attributes, infer facts from natural
language, or locate users. No existing detector or model is being evaluated.

## Limits and next step

The model assumes complete candidate worlds, correct initial recipient
knowledge, trusted universe/actual index/policy/audience binding, and exact
deterministic observations. Counting distinct values is not a probability,
anonymity, differential privacy, or real-world leakage metric. The guard does
not model external side information, audience collusion across separate
scopes, timing/error/resource side channels, untrusted internal code,
adaptive probabilistic priors, approximate inferences, persistent histories,
multi-process/durable transactions, delivery acknowledgments, or policy
revocation. The decision-bit protection is only with respect to the modeled
outcomes conditioned on the same known history and fixed policy. State is
in-memory, and the underscore audit method is a trusted test inspection,
not an exposed API or a security boundary. Do not connect this to actual
user data or use it as an authorization oracle.

Next gate: independently review the threat model and counterexamples:
initial external knowledge, mistaken audience equivalence, partial delivery,
restart/multiple workers, uncertain world models, policy changes and leakage
from the control plane. Then design an explicit state and permission contract.
A separate reviewed experiment/permission is required for live model calls
or any production integration. No new CI, deploy, paid API, or publication workflow is configured.
The inherited workflow is pinned to a different branch and this lab branch
does not match its push trigger.
