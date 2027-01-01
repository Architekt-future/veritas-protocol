# Veritas Protocol v30.8 — Governed Evolution

**Release date:** 2027-01-01. **License:** CC BY 4.0. **Author:** Dmytro Kholodniak.
**Research/editorial contributions:** Luna and Clio (AI agents); their respective engineering and independent review contributions are documented in the corpus. No claim of legal AI authorship.

This release combines the deployed Veritas detector with a bounded offline, review-governed inheritance mechanism, informed by the separately published [CHIMERA v0.1.0 Research Preview](https://doi.org/10.5281/zenodo.25843007). It is not a release of autonomous CHIMERA production authorization.

## Functional changes and evidence

- The context-completeness checker now handles explicitly attributed sources, scoped audit recommendations and counterfactual context, and distinguishes a proposition asserted by the author from an explicit counterexample to an embedded assumption. Independent assertions remain eligible for contextual signals.
- Two successive corrections were tested against frozen and inherited synthetic controls. First replay: 12/12 cases, one target correction, 11 preserved. Second replay: 18/18 cases (6 appended, two target corrections, all previous 12 preserved). The independent review found a rename loophole in the test inheritance guard; v0.2 corrects it, retaining test IDs and statuses, not merely a count.
- Second replay: 230 passing regression tests, three unchanged skips, 11/11 separate inheritance tests. On the release metadata staging tree, 233 tests ran (231 passed, two skipped due to an available local fixture); 11/11 gate tests passed. These are bounded engineering controls, not an accuracy estimate.
- 12/12 live API controls on functional commit [0358e10](https://github.com/Architekt-future/veritas-protocol/commit/0358e1070a74f09e79e3afcc9bdff8f5c3fdcc5d) ([deployment](https://dashboard.render.com/web/srv-d5u6sq7fte5s7392o8p0/deploys/dep-dcrqepnlk1mc73avb8d0)). The full discovery articles "Від речі до кріпака II" and "Сферичний контроль" reached 0.00 contextual advisory score with entropy 0.150 and 0.212 respectively, preserving substantive signals. No paid Witness call or schema migration.
- Release-specific changes relative to the verified functional commit are metadata (including APP_VERSION so future request logs distinguish releases), documentation, and historical evidence, not changes to detector logic.

## Reproduce

The exact ledgers, gate, runners, tests, and reports are located in [experiments/veritas-learning](experiments/veritas-learning/README.md). Historical reports remain as generated, with exact commit, ledger, evaluator, and test pins. Read the README before executing trusted candidate code; the runner is not an OS sandbox, and external services need not be connected.

In a Git checkout with dependencies installed and the recorded commits available, run the separate inheritance tests:

```sh
cd experiments/veritas-learning
python -m unittest -v test_gate test_gate_v2
python gate.py --repo ../.. --baseline 47ea278aca328c818b881443b3c7fc7aa6b88a95 \
  --candidate 41da9695a6de3e3edf5b883af68f1947ea8b695e \
  --ledger ledger-v2.json --prior-ledger ledger-v1.json \
  --prior-sha256 a38b1f356f4d0efbe233c096dc748f3c1fe7a2840aa872379b54219f106d081d \
  --report reproduced-v2.json
```

The supplied reports preserve adjudicated expectations and outcomes, not the articles' full text or private production logs. The SQL example reads aggregate telemetry only: observations, disagreement and agreement are not truth labels. There is no automatic production promotion, no new data collection, no basis for a claim of autonomous criteria generation or phenomenal consciousness. Release and production authority remain separately controlled.

**Rollback:** functional predecessor 47ea278aca328c818b881443b3c7fc7aa6b88a95.

**Previous Veritas archive:** https://doi.org/10.5281/zenodo.22726764  
**Repository:** https://github.com/Architekt-future/veritas-protocol  
**Live prototype:** https://veritas-protocol.onrender.com
