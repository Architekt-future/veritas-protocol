# CHIMERA → Veritas: inheritance of corrections (v0.1)

**Offline review gate**, not a self-deploying detector, not a live S2 authorization
stream. This is the first operational learning loop for the context-completeness
checker. Existing application behaviour and production authority are unchanged.

## From observation to a correction

1. Run `telemetry_snapshot.sql` read-only against the authorized Supabase
   project. Keep the aggregate privately. It returns counts, not customer input,
   URLs, request IDs, per-input hashes, or witnesses' raw replies.
2. Investigate an actual disagreement or error with independently reviewable
   evidence. Obtain the expected result and reason before testing a fix. Use
   synthetic or otherwise explicitly permitted inputs; never copy raw logs.
   Signals, guard overrides, disagreement and agreement are observations, not
   truth labels. In the inspected schema the request log has hashes/status;
   trigger log lacks a stable case hash, exact code pin and context dimensions.
   Do not guess joins by timestamps or infer a false-positive rate from counts.
3. Append the reviewed fixture to a new ledger revision, with unique ID,
   text digest, exact expected context dimensions and rationale/provenance.
   Keep the previous accepted ledger external to the candidate; prior digest
   must be supplied from a trusted source. A changed historical expectation
   requires separate methodological review and a new explicitly versioned
   evaluation, never silently overwriting this ledger.
4. Propose a narrowly scoped checker patch on a branch. Run both exact Git
   revisions on the same frozen inputs through the offline API. The candidate
   has to preserve all reviewed dimension expectations, all protected
   non-target outputs (entropy, triggers, automatic-Witness flag, advisory-only
   status, scope advisories), and the unchanged inherited regression suite.
5. The report can yield ELIGIBLE_FOR_REVIEW, NO_IMPROVEMENT, HOLD or UNKNOWN.
   A known error must actually be corrected; matching the previous build is
   not an improvement. Have the result reviewed independently before explicit
   approval to merge/deploy. Retain the report, fixture revision and rollback
   commit. Gate output never authorizes publication or deployment.

## Historical replay

In this initial seed, the approved correction `47ea278` is compared with its
actual parent `07681bfa` (see
[correction](https://github.com/Architekt-future/veritas-protocol/commit/47ea278aca328c818b881443b3c7fc7aa6b88a95)).
Twelve reduced synthetic fixtures, including an attributed claim, genuine
unqualified assertions, unrelated links, an actual model and an explicit
counter-position, are inherited. These are engineering regression controls,
not a new blinded evaluation or accuracy estimate. The previous false-positive
on a long published article is documented by the correction; its full input
is not copied here.

From this directory, with Veritas dependencies installed and both commits
available in the local repository:

```sh
python gate.py --repo ../.. --baseline 07681bfa --candidate 47ea278 \
  --ledger ledger-v1.json --prior-ledger ledger-v1.json \
  --prior-sha256 a38b1f356f4d0efbe233c096dc748f3c1fe7a2840aa872379b54219f106d081d \
  --report replay-v1.json
python -m unittest -v test_gate
```

Use an independently pinned **trusted evaluator** and prior ledger for future
runs. The CLI accepts only a context checker change and additions (not edits
or deletions) of top-level regression tests; an expansion to other modules
requires a separately reviewed gate scope. It runs trusted project Python, not
arbitrary untrusted code; clearing credentials, disabling background startup,
blocking socket connections in the API probe, and isolating snapshots are
not an OS sandbox. The existing suite is run with logging disabled and no
credentials, using its mocked controls. Run untrusted candidates only within
an independently enforced no-network/no-secret sandbox.

No paid or live Witness call; no database DDL/DML; no new production telemetry;
no auto-promotion. Model quality, source truth, and live deployment remain
outside the test. Human/independent caller must own the pins and promotion.

## v0.2: second correction and independent guard review

The independent bounded review found that Git rename detection could hide an
inherited test's old path and the old gate compared test counts, not identities.
The v0.2 gate disables rename detection and compares structured unittest IDs
and outcomes, including skip reasons. New tests must pass. Historical v1
evidence is unchanged; `test_gate_v2.py` reproduces the rename counterexample
and checks that an equal count is not enough.

The second ledger revision appends six cases, preserving all twelve v1 cases
exactly. Its target is an explicitly rejected embedded assumption, not a
generic exception for words such as “always”. A real counterexample may refute
a claim without endorsing its universal quantifier; a generic disclaimer or
independent assertion must not get a free pass. The expected dimensions were
frozen before editing the candidate checker. Ledger pin:
`440eea16f72f7a641c412b1f6099fa9ff0623ba57922a62f5926850b6e6ba240`.

Use `ledger-v2.json` with `ledger-v1.json` as the trusted prior. The evaluator's
new output includes test identities and statuses; historical `replay-v1.json`
is not regenerated by this revision. No change to production authority.

## v0.3: finite archival transfer and an explicit operational contrast

The third ledger revision adds sixteen synthetic cases while preserving all
18 v2 cases without changes. Four targets distinguish retrospective transfer
of a numbered set of hyperlinks to an archive and rhetorical equality of
authors followed immediately by a related declaration-versus-architecture
contrast. Twelve new preservation controls keep independent allegations,
unbounded or non-archival assertions, generic, distant and unrelated contrasts
eligible. Historical v1 and v2 evidence remains unchanged.

Ledger pin: `8a6073db0bbb3710c5093dde3d05872f8e6078d00601c9b948a2eef683252086`.
See `replay-v3-summary.md` and `replay-v3.json` for the committed candidate,
prior pin, full structured suite identity comparison and bounded result.
This does not change production authority.
