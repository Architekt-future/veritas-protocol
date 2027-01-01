# Veritas × Foresight: decision horizon (research preview)

An isolated, opt-in integration of the existing Veritas Terminal and the
[Foresight v0.3 candidate](https://github.com/Architekt-future/veritas-foresight/tree/f3fb7a40e06996b9ba9cef914e8a6ae2356ff80a)
from draft PR #11. This is not a new Veritas production release, not approval of
CHIMERA production authority, and not a claim of general calibrated predictive
skill. The private P01 pilot is not bundled, re-estimated, or connected.

## Run locally

Install the existing Veritas requirements in an isolated Python environment.
Do not connect production secrets, Supabase, Anthropic, or any paid service for
this preview. Existing Veritas can use network context and paid Witness if
configured; the Foresight pages themselves never initiate those calls.

```sh
VERITAS_FORESIGHT_PREVIEW=1 python app.py
# visit http://localhost:10000/; select Foresight
```

With the flag absent or not exactly `1`, the original terminal HTML is served
byte-for-byte and preview routes are not registered. The original source
`index.html`, detector, logs, database schema, auth, Witness, purple gradient,
and APP_VERSION are unchanged. The feature flag is independent of the existing
deployment. No change to production configuration is included.

## What the UI does

- A navigation link opens a separate responsive Ukrainian/English interface.
  The explicit **Transfer analysis** control copies the full original response
  of an already-run Veritas analysis into same-tab session storage, used once
  and cleared immediately on arrival. It does not initiate a new analysis or
  Witness call. The user must explicitly validate and attach the signal. The
  submitted diagnostic binds the exact full article text and parsed raw
  response to hashes; it never becomes a truth label or assigns an LR. The
  version shown reflects the exporting terminal page; independently prove the
  actual deployment for formal provenance. Do not send sensitive evidence to a
  public deployment.
- Build a new binary forecast with an explicit deadline, YES/NO rules,
  resolution source, prior (explain a non-.5 prior), and optionally one
  declared source group. Current server UTC determines issue time. Canonical
  source origins are unique, dependent evidence belongs in one declared group.
  Its likelihood ratio is an analyst assumption, not automatically inferred.
- Existing verified forecast bundles (including multiple questions) can be
  imported using BASE and HEAD from an **independently retained** receipt.
  SHA-256 integrity does not prove issue time, truth or actual independence.
  No external timestamp/provenance verification is claimed. Imported historical
  and synthetic packets are read-only. The built-in synthetic demo contains a
  80% → 28.57% revision, matched first/latest scoring, and missing/pending
  controls. It is not a current forecast.
- Append one new evidence root to a new or existing group, with a reason,
  timestamps and explicit unresolved-outcome declaration. Keep the original
  prior and immutable prior versions; the latest group estimate is recomputed.
  The browser form handles append/new-source revisions; advanced source
  replacement and multi-source creation remain in the pinned offline CLI.
  The frontend records the source's declared availability time and checks the
  v0.2 bounds. It cannot itself establish the source or unresolved status.
- After deadline, record YES/NO/UNKNOWN/CANCELLED with resolution source/basis
  and optional earliest conclusive timestamp. Brier and matched first/latest
  scores use the inherited rules; missing outcomes are not NO, and contaminated
  or unknown cutoffs are excluded where appropriate.
- The sensor view shows the pinned NOAA retrospective report with identical
  denominators, missing and adverse-reversal controls. See the [original
  study](https://github.com/Architekt-future/veritas-foresight/blob/f3fb7a40e06996b9ba9cef914e8a6ae2356ff80a/experiments/forecast_sensors.md)
  for source slice, assumptions and reproduction. The weather archive is
  reconstructed, not vintage-blind. An optional assessed case can use a
  bounded uploaded v0.3 dataset or the synthetic fixture; the output explains
  the past-calibrated signals and conflicts. The candidate is not converted
  into a prospective LR, not automatically applied to the ledger, and NOAA
  weights must not transfer to P01 or any unrelated real forecast.

## Isolation and integrity

The preview routes are `/foresight`, `/foresight/assets/...`, and
`/foresight/api/...`. The new API is deliberately outside the existing
`/api/*` request logger, so its body does not enter Supabase request logs or
get prematurely parsed before its limits. It uses no database, long-lived
server state, model inference, RSS, URL retrieval, paid tools or automated
authorization. Browser memory is cleared on exit; download the JSON after
every revision and retain the independent pin. Same-tab transfer is explicit
and transient; downloaded files are the user's responsibility.

Request size: 600,000 bytes; new bundle envelope capped at 500,000 bytes, leaving room for later revision inputs; forecast UI maximum eight questions, 24 evidence
roots/records per question, 12 groups per question, 12 revision events. Sensor
assessment maximum 256 cases, 2,400 observations, eight sources. Concurrent
POST work per worker is bounded by a nonblocking lock; this is not a
production-ready distributed limiter or an isolation proof. Cross-site POST
origins rejected; no cookies or privileged actions needed. CSP, no-store
responses, and text-only rendering for untrusted inputs; no third-party
scripts. Existing global operational infrastructure remains separate;
production resource isolation, access controls and storage policy would need
explicit review before enabling this in the public service. The UI offers no
automatic actions on forecasts.

**Wire-format regression fixed:** JSON number spelling matters to the inherited
Python digest (`4.0` and `4` are different canonical bytes). Browser
parse/stringify normalizes integral floats to integers. The server therefore
returns an exact JSON string for the bundle and report; the browser passes
and downloads that string unchanged, and imports raw file bytes with
independently supplied BASE/HEAD. It never lets a displayed or reserialized
object substitute for the anchored packet. A negative test rejects the
modified number spelling. Raw Veritas response text is similarly captured
before browser-side mutation. JSON duplicate keys are rejected by the
server parser.

## Vendored source

`forecast_preview/vendor/provenance.json` pins the exact upstream commit,
original and vendored SHA256 values. Only relative intra-package imports are
adapted; all algorithms are unchanged. Foresight code is MIT, copyright
Dmytro Kholodniak 2026; the original license is included. Public NOAA result
and synthetic fixtures are pinned copies; no private data is present.
`forecast_preview/fixtures/forecast_sensor_noaa_manifest.json` preserves
NOAA source metadata. The upstream code contains additional offline
experiments that are not added as public endpoints.

## Verification

- Run `python -B -m unittest -q` and `node test_context_scope_ui.js` from
  repository root. The preview contract tests use only Flask's local test
  client, mock issue time where needed, do not call production services.
- Upstream Foresight at exact head f3fb7a4: `python -B -m unittest -q`
  (125 tests).
- Browser smoke `node test_forecast_preview_ui.js`, using Playwright and
  Chromium and two isolated local instances without external secrets.
  Enable the feature on port 18451, disable it on 18452 (or use
  Foresight test origins via `FORESIGHT_TEST_ORIGIN` /
  `FORESIGHT_OFF_ORIGIN`). The test blocks external browser requests. Use
  a network-disabled environment if possible; tests ran with outbound
  Python requests stubbed to fail and no API keys. Set `CHROMIUM_BIN`
  to the executable if needed. Optional `FORESIGHT_SCREENSHOT_DIR`.
  Smoke covers byte-identical disabled terminal, actual local analysis,
  explicit handoff, freeze, pre-outcome append, export/import and wrong-pin
  rejection, sensor report, synthetic case, both languages, mobile viewport
  and no page errors. No live or public service deployment was performed.

Rollback of the candidate is leaving the flag off, or not merging the draft
PR. No schema migration or new resource is needed to reproduce locally.
