# Veritas → Foresight unified workflow (v40.0 deployment)

The existing terminal now offers **Analyze & forecast** alongside Analyze and
the v30.9 manual handoff. A fresh exact Veritas response is obtained through the
existing form (text or URL), or a matching successful current response is reused.
No new Witness/provider calls are introduced; any existing automatic Witness
synthesis follows the established terminal pathway. The full raw response and
submitted URL (if any) travel transiently in same-tab session storage, and the
joint editor consumes that packet once. The server verifies exact full-text
diagnostic consistency before preparing suggestions. A changed form cannot
reuse stale evidence; a failed analysis cannot hand off the previous result.

The new bounded `propose` route identifies exact excerpts with explicit
prospective language in Ukrainian and English (and a few shared Russian forms).
It retains the original full signal, exact code-point spans, and literal date
mentions, including negative and conditional phrasing. Date mentions are not
deadlines. This is a conservative lexical suggestion method, not causal
inference, truth verification, semantic entailment, or a calibrated model.
Long or implicit prospective statements may not be detected; no match means
manual problem formulation, not that no future event exists. A candidate is
unreviewed and has no probability, inferred LR, or decision authority.

Select an excerpt to prefill a provisional question; review its meaning,
supply distinct YES/NO rules, a future UTC deadline, resolution source,
canonical origin, publication and knowledge timestamps, explicit prior
and LR rationale. Nothing is frozen automatically. The source URL may be
prefilled from the actual form; it is not independently verified. An entered
text has no invented author or publication date. Evidence must stay identical
to the attached Veritas full-text diagnostic in the integrated draft.
If any field changes, review must be renewed before freezing. The joint freeze endpoint rechecks the supplied original raw diagnostic against the evidence and requires explicit review; it does not attest server origin. Use the existing
manual workflow for unrelated forecasts or revisions.

The existing prospective, append-only freeze/revise/score logic and its
independent base/head pins are preserved. No new database table, private
P01 access, paid inference, model-derived probability, automatic authorization,
or transfer of weather-specific sensor weights. The feature-gate stays off by
default. Historical demo and existing manual handoff continue to work.

The user approved deployment of v40.0 to the existing Render service. No new
Zenodo archive is included in this deployment; the terminal identifies its
previous published v30.9 archive.

## Local verification on the v30.9 base

- 247 Python tests: 244 passed, 3 inherited fixture skips.
- 5 inherited UI state checks passed.
- Real local Chromium: one existing analysis call → automatic candidate editor →
  exact full diagnostic → explicit review → illustrative 80% frozen estimate;
  verified that changing the form blocks stale transfer, identical input reuses
  the existing result, and no-match leaves question/prior unresolved. Ukrainian,
  English and a 390 px viewport passed.
- Inherited live-local browser workflow: flag-off byte identity, manual
  transfer, 80% → 28.6% revision, raw export/import independent pin rejection,
  sensor report and synthetic case, language and mobile controls passed.
- Both browser tests use the local app, no production secrets, network calls
  stubbed and external browser requests blocked.

Reproduce with the existing isolated Python requirements and
`node test_foresight_unified_ui.js` pointed at the enabled local instance.
