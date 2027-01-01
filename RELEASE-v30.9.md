# Veritas Protocol v30.9 — Foresight Decision Horizon / Горизонт рішень

**Release date:** 2027-01-01. **Author:** Dmytro Kholodniak (Architekt-future) + Veritas AI Collective. **Research and engineering contribution:** Luna (AI research/editorial agent); Clio reviewed the PR documentation and evidence boundaries without independently rerunning the tests. **License:** CC BY 4.0 for Veritas; vendored Foresight modules retain MIT, and public NOAA data retain their source terms.

**Version DOI:** [10.5281/zenodo.25875832](https://doi.org/10.5281/zenodo.25875832) (reserved for this version; registered on publication).
**Previous Veritas version:** [v30.8, 10.5281/zenodo.25867822](https://doi.org/10.5281/zenodo.25867822).
**CHIMERA:** [v0.1.0 separate research preview](https://doi.org/10.5281/zenodo.25843007).
**Foresight upstream:** pinned [f3fb7a40e06996b9ba9cef914e8a6ae2356ff80a](https://github.com/Architekt-future/veritas-foresight/tree/f3fb7a40e06996b9ba9cef914e8a6ae2356ff80a), candidate PR 11. Integration [PR 32](https://github.com/Architekt-future/veritas-protocol/pull/32), functional tree ca3ca1ffd378b535398221426a671866ffab612c.

## Functional release

The Veritas terminal gains an isolated, opt-in research-preview view with Ukrainian/English and responsive mobile layouts. Veritas diagnosis can be transferred explicitly by the user with exact analyzed text and raw response, but never silently converted into a probability. Foresight binds an explicit binary question, YES/NO rules, deadline, prior, source origins, declared dependency groups and assessed likelihood ratios to an immutable initial snapshot. Append-only evidence-bound revisions retain earlier checkpoints. Resolution states include missing/unknown/cancelled, not just YES/NO, with matched first/last Brier comparison. Users retain exportable JSON and independently stored pins; no server forecast persistence, new paid call, RSS or URL fetching from this module, authorization or automated decision is added. No private P01 material or weights is included or changed.

The separate sensor view identifies time-masked weak signals, anomalies, conflicts and missing observations; weights learn only from earlier resolved labels, with shrinkage and conservative grouping. This is a candidate research interface, not a meteorological service or a generalized forecast model. In the fixed reconstructed NOAA GHCN-Daily replay (assumed three-day availability lag; 1,461 test cases 2020–23), Brier is 0.07197616 vs rolling seasonal 0.07989161 and single-sensor 0.07557934. All-missing equals the seasonal baseline, reversal worsens to 0.10624984. All comparisons use the same cases. No statistical significance or vintage-blindness established; the synthetic group in another control lost to the single sensor. The exact upstream study and manifest are linked in the documentation.

## Tests and operational boundaries

- 244 Python tests: 241 PASS, 3 existing missing-fixture SKIP; 5 legacy scope-UI states passed. Upstream Foresight 125/125 at exact pin.
- Chromium local smoke: disabled root unchanged apart from release metadata, preview route absent; opt-in terminal actual analysis → explicit transfer → 80% initial, 28.6% revised → exact export/import, wrong head rejected → sensor report/case → UK/EN → mobile 390px. Two successful runs on functional implementation, no browser page errors or external browser requests. Python network blocked in smoke, no API credentials.
- Integration identified that JS JSON serialization normalized 4.0 to 4, breaking inherited SHA-256. The fix keeps the server's canonical serialized bundle, original raw analysis and report unchanged across browser transport. Negative test rejects numeric-spelling modification. This is an integrity regression control, not a new inference metric.
- Human-authorized deployment is separate from the software's capabilities. Feature flag defaults off; turn on `VERITAS_FORESIGHT_PREVIEW=1` for this new view. The existing detector, Witness, database schema, CHIMERA decision authority and private P01 are unchanged. The new endpoints are outside existing request logging, stateless and bounded, with per-worker concurrency guard; not an isolation proof or production-scale distributed rate limiter.
- No claim of phenomenal consciousness, independent real-world generalization, complete source authenticity, or autonomous production authorization.

## Reproduce / rollback

See [docs/foresight-integration-preview.md](docs/foresight-integration-preview.md) for the exact upstream pin, vendoring, fixture limits, local run instructions, raw wire-format contract, and browser smoke. Use existing Python requirements; `python -B -m unittest -q`; `node test_context_scope_ui.js`. For the live feature turn off the flag to hide it, or roll back to verified predecessor `d7ba50550900e49592b11a789aaf00bf3da31c35`. No schema rollback needed.

Repository: https://github.com/Architekt-future/veritas-protocol
Live service: https://veritas-protocol.onrender.com
