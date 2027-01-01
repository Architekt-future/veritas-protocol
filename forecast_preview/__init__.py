"""Opt-in, stateless Veritas/Foresight integration research preview."""
from __future__ import annotations

import json
import os
import threading
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlsplit

from flask import Blueprint, Response, abort, jsonify, request, send_from_directory

from .vendor.foresight_forecast import freeze, digest, stamp, utc, verify, veritas_observation
from .vendor.foresight_revision import replay, revise, score_revisions
from .vendor.foresight_sensors import Dataset
from .proposals import proposals

ROOT = Path(__file__).resolve().parent
HEAD = 'f3fb7a40e06996b9ba9cef914e8a6ae2356ff80a'
MAX_BODY = 600_000
MAX_QUESTIONS = 8
MAX_EVIDENCE = 24
MAX_GROUPS = 12
MAX_REVISIONS = 12
MAX_SENSOR_CASES = 256
MAX_SENSOR_OBSERVATIONS = 2400
MAX_SENSOR_SOURCES = 8
_LOCK = threading.Lock()
bp = Blueprint('foresight_preview', __name__)


def install(app):
    """No route registration or navigation by default; no new DB or paid endpoint."""
    enabled = os.environ.get('VERITAS_FORESIGHT_PREVIEW') == '1'
    app.config['FORESIGHT_PREVIEW_ENABLED'] = enabled
    if enabled:
        app.register_blueprint(bp)


def home_html(index, version):
    """Inject navigation only into the opt-in representation; original index untouched."""
    marker = '    <!-- INPUT PANEL -->'
    if index.count(marker) != 1:
        raise RuntimeError('preview navigation anchor changed')
    nav = """
    <nav aria-label="Veritas / Foresight" style="display:flex;gap:12px;flex-wrap:wrap;align-items:center;margin-bottom:18px;border:1px solid #8290a8;border-radius:10px;padding:12px;background:#14192b">
      <span aria-current="page" style="color:#e0e0e0">● Veritas</span>
      <a id="foresight-nav" href="/foresight?lang=uk" onclick="this.href='/foresight?lang='+currentLang" style="color:#00d4ff;text-decoration:underline">🔭 Foresight · Research preview</a>
      <button type="button" class="lang-btn" style="color:#e0e0e0;border:1px solid #8290a8;border-radius:8px" id="foresight-transfer">Останній аналіз → Foresight / Transfer last analysis</button>
      <button type="button" class="lang-btn" style="color:#e0e0e0;border:1px solid #8290a8;border-radius:8px" id="foresight-joint">🔍 + 🔭 Аналіз і прогноз / Analyze & forecast</button>
      <span id="foresight-transfer-status" role="status" style="font-size:.8em;color:#e0e0e0"></span>
    </nav>
    <script>
    function matchingSubmission() {
        const input = {url:document.getElementById('urlInput').value.trim(),text:document.getElementById('textInput').value.trim()};
        const submitted=window._foresightSubmitted;
        return submitted && (submitted.url ? input.url===submitted.url : !input.url && input.text===submitted.text);
    }
    function transferToForesight(joint) {
        const status = document.getElementById('foresight-transfer-status');
        const result = window._lastVeritasResult;
        const raw = window._foresightRawAnalysis;
        const submitted = window._foresightSubmitted;
        if (!matchingSubmission() || document.getElementById('analyzeBtn').disabled) {
            status.textContent = currentLang === 'uk' ? 'Поточна форма змінилася. Виконайте новий аналіз.' : 'The form changed. Run a fresh analysis.';
            return;
        }
        if (!result || !raw || typeof result.article_text !== 'string' || !result.article_text) {
            status.textContent = currentLang === 'uk' ? 'Спочатку виконайте аналіз Veritas.' : 'Run a Veritas analysis first.';
            return;
        }
        try {
            const packet = JSON.stringify({response_json:raw,version:__VERSION__,joint:joint,source_url:submitted.url||''});
            if (new TextEncoder().encode(packet).length > 500000) throw Error('too large');
            sessionStorage.setItem('veritas-foresight-handoff-v1', packet);
            location.assign('/foresight?lang='+currentLang);
        } catch (e) {
            status.textContent = currentLang === 'uk' ? 'Передача недоступна або завеликий результат.' : 'Transfer unavailable or result too large.';
        }
    }
    document.getElementById('foresight-transfer').addEventListener('click',()=>transferToForesight(false));
    document.getElementById('foresight-joint').addEventListener('click',async function () {
        const normal=document.getElementById('analyzeBtn');
        if(normal.disabled||this.disabled)return;
        this.disabled=true;
        try {
            if(!matchingSubmission()||!window._foresightRawAnalysis)await analyze();
            const raw=window._foresightRawAnalysis;
            // Do not interrupt the terminal's already-running synthesis. The
            // handoff still uses the original exact response, not the modified UI object.
            if(window._foresightWitnessPending)await window._foresightWitnessPending;
            if(raw&&raw===window._foresightRawAnalysis)transferToForesight(true);
        } finally { this.disabled=false; }
    });
    </script>
    """.replace('__VERSION__', json.dumps(version))
    capture = '        window._lastVeritasResult = data;'
    clear = '    window._lastVeritasResult = null;'
    start = 'async function analyze() {'
    witness = '            callWitnessSynthesis(data);'
    if index.count(capture) != 1 or index.count(clear) != 2 or index.count(start)!=1 or index.count(witness)!=1:
        raise RuntimeError('preview analysis handoff anchor changed')
    return (index.replace(marker, nav + '\n' + marker, 1)
            .replace(start,start+'\n    window._foresightRawAnalysis=null;window._foresightSubmitted=null;window._foresightWitnessPending=null;',1)
            .replace(witness,'            window._foresightWitnessPending = callWitnessSynthesis(data);',1)
            .replace(capture,capture+'\n        window._foresightRawAnalysis = rawText;\n        window._foresightSubmitted = {url:urlVal,text:textVal};',1)
            .replace(clear,clear+'\n    window._foresightRawAnalysis = null;\n    window._foresightSubmitted = null;\n    window._foresightWitnessPending = null;'))


def _clock():
    return stamp(datetime.now(timezone.utc))


def _limit(x, maximum, name):
    if not isinstance(x, list) or len(x) > maximum:
        raise ValueError(f'{name}: limit {maximum}')
    return x


def _spec_bounds(spec):
    if not isinstance(spec, dict):
        raise ValueError('spec object required')
    for q in _limit(spec.get('questions'), MAX_QUESTIONS, 'questions'):
        if not isinstance(q, dict):
            raise ValueError('question object required')
        _limit(q.get('evidence'), MAX_EVIDENCE, 'evidence')
        _limit(q.get('groups'), MAX_GROUPS, 'groups')


def _chain_bounds(chain):
    for event in _limit(chain, MAX_REVISIONS, 'revisions'):
        patch = event['payload']['patch']
        _patch_bounds(patch)


def _patch_bounds(patch):
    _limit(patch.get('new_evidence'), MAX_EVIDENCE, 'new evidence')
    _limit(patch.get('source_revisions'), MAX_EVIDENCE, 'source revisions')
    _limit(patch.get('groups'), MAX_GROUPS, 'groups')


def _strict_json(raw):
    def pairs(xs):
        result = {}
        for k, v in xs:
            if k in result:
                raise ValueError('duplicate JSON key')
            result[k] = v
        return result
    def reject_constant(x):
        raise ValueError('nonfinite JSON value')
    return json.loads(raw, object_pairs_hook=pairs, parse_constant=reject_constant)


def _wire(obj):
    # Preserve Python's canonical numeric representation across the browser.
    # JavaScript JSON.parse/stringify cannot distinguish 4.0 from 4.
    return json.dumps(obj, ensure_ascii=False, sort_keys=True, separators=(',', ':'), allow_nan=False)


def _decode_bundle(d):
    if 'bundle_json' not in d:
        return d
    if 'snapshot' in d or 'chain' in d:
        raise ValueError('ambiguous structured and raw forecast bundles')
    raw=d['bundle_json']
    if not isinstance(raw,str) or len(raw.encode('utf-8'))>MAX_BODY:
        raise ValueError('oversize forecast bundle')
    packet=_strict_json(raw)
    if not isinstance(packet,dict):
        raise ValueError('bundle object required')
    snapshot=packet.get('snapshot',packet)
    chain=packet.get('chain',[])
    return {**d,'snapshot':snapshot,'chain':chain}


def _json_body():
    origin = request.headers.get('Origin')
    if origin:
        url = urlsplit(origin)
        if url.scheme not in ('http', 'https') or url.netloc != request.host:
            abort(403)
    if request.headers.get('Sec-Fetch-Site') == 'cross-site':
        abort(403)
    if not request.is_json:
        abort(415)
    if request.content_length is not None and request.content_length > MAX_BODY:
        abort(413)
    raw = request.stream.read(MAX_BODY + 1)
    if len(raw) > MAX_BODY:
        abort(413)
    data = _strict_json(raw)
    # Reject deeply nested and excessively wide structures before contract operations.
    work, count = [(data, 0)], 0
    while work:
        obj, depth = work.pop()
        count += 1
        if depth > 28 or count > 110_000:
            raise ValueError('JSON structure exceeds preview bounds')
        if isinstance(obj, dict):
            work.extend((x, depth+1) for x in obj.values())
        elif isinstance(obj, list):
            work.extend((x, depth+1) for x in obj)
        elif isinstance(obj, str) and len(obj) > MAX_BODY:
            raise ValueError('oversize field')
    if not isinstance(data, dict):
        raise ValueError('JSON object required')
    return data


def _context(d):
    snapshot = d['snapshot']
    base, head, chain = d['expected_base'], d['expected_head'], d['chain']
    _spec_bounds(snapshot['payload']['spec'])
    _chain_bounds(chain)
    p, states, latest = replay(snapshot, base, chain, head)
    for state in states.values():
        _spec_bounds({'questions':[state['spec']]})
    return p, states, latest


def _view(d):
    p, states, latest = _context(d)
    return {
        'mode':p['spec']['mode'], 'cohort_id':p['spec']['cohort_id'],
        'base':d['expected_base'], 'head':d['expected_head'], 'last_issued_at':latest,
        'external_timestamp_verified':False,
        'questions':[{**v['spec'], 'forecast':v['forecast'], 'versions':v['versions']}
                     for v in states.values()],
        'candidate_only':True, 'production_authority':False,
    }


def _bundle(snapshot, chain, head=None):
    base = snapshot['sha256']
    bundle = {'snapshot':snapshot,'chain':chain,'expected_base':base,'expected_head':head or base}
    wire=_wire({'snapshot':snapshot,'chain':chain})
    envelope=_wire({'bundle_json':wire,'expected_base':base,'expected_head':head or base})
    if len(envelope.encode('utf-8'))>MAX_BODY-100_000:
        raise ValueError('preview bundle limit reached; retain the earlier checkpoint and use the offline CLI')
    return {'bundle':bundle, 'bundle_json':wire, 'view':_view(bundle)}


def _fixture(name):
    return json.loads((ROOT/'fixtures'/name).read_text(encoding='utf-8'))


def _demo():
    snapshot = freeze(_fixture('forecast_contract_demo.json'), '2026-01-01T00:00:00Z')
    chain = revise(snapshot,snapshot['sha256'],[],snapshot['sha256'],
                   _fixture('forecast_revision_demo.json'), '2026-01-02T00:00:00Z')
    bundle = _bundle(snapshot,chain,chain[-1]['sha256'])
    bundle['report'] = score_revisions(snapshot,snapshot['sha256'],chain,chain[-1]['sha256'],
                                       _fixture('forecast_revision_resolutions_demo.json'),
                                       '2026-01-06T00:00:00Z')
    bundle['report_json'] = _wire({'report':bundle['report'],'sha256':digest(bundle['report']),'resolutions':_fixture('forecast_revision_resolutions_demo.json')})
    return bundle


@bp.after_request
def no_cache(resp):
    resp.headers['Cache-Control'] = 'no-store'
    resp.headers['X-Content-Type-Options'] = 'nosniff'
    resp.headers['Referrer-Policy'] = 'no-referrer'
    resp.headers['Cross-Origin-Resource-Policy'] = 'same-origin'
    return resp


@bp.route('/foresight')
def page():
    r = send_from_directory(ROOT/'assets','index.html')
    r.headers['Content-Security-Policy'] = "default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; connect-src 'self'; object-src 'none'; base-uri 'none'; frame-ancestors 'none'; form-action 'none'"
    return r


@bp.route('/foresight/assets/<name>')
def asset(name):
    if name not in {'preview.css','preview.js'}:
        abort(404)
    return send_from_directory(ROOT/'assets',name)


@bp.route('/foresight/api/<action>', methods=['GET', 'POST'])
def api(action):
    if request.method == 'GET':
        if action == 'version':
            return jsonify({'status':'preview','upstream':HEAD,'persistence':False,'production_authority':False})
        if action == 'demo':
            return jsonify(_demo())
        if action == 'sensor-report':
            return jsonify({'noaa':_fixture('forecast_sensor_noaa_report.json'),
                            'synthetic':_fixture('forecast_sensor_synthetic_report.json'),
                            'manifest':_fixture('forecast_sensor_noaa_manifest.json')})
        abort(404)
    if action not in ('freeze','inspect','revise','score','diagnostic','assess','propose'):
        abort(404)
    if not _LOCK.acquire(blocking=False):
        return jsonify(error='Forecast preview busy; retry manually.'),503
    try:
        d = _json_body()
        if action == 'freeze':
            spec=d['spec']
            _spec_bounds(spec)
            if spec.get('mode') != 'prospective':
                raise ValueError('UI creation uses current server UTC only; synthetic data use demo.')
            if 'joint_review' in d:
                # The integrated editor explicitly requires a fresh review of
                # the exact full diagnostic. Recheck rather than trusting JS's
                # stored copy; this is consistency, not server-origin attestation.
                review=d['joint_review']
                if not isinstance(review,dict) or review.get('confirmed') is not True:
                    raise ValueError('joint analysis requires explicit review')
                response=_strict_json(review['response_json'])
                text=response['article_text']
                obs=veritas_observation(response,text,review['version'])
                if len(spec['questions'])!=1:
                    raise ValueError('joint editor requires one reviewed question')
                evidence=spec['questions'][0]['evidence']
                if len(evidence)!=1 or evidence[0].get('text')!=text or evidence[0].get('veritas')!=obs:
                    raise ValueError('joint evidence must match the exact full reviewed diagnostic')
            return jsonify(_bundle(freeze(spec,_clock()),[]))
        if action in ('diagnostic','propose'):
            if 'response_json' in d and 'response' in d:
                raise ValueError('ambiguous diagnostic wire formats')
            response=_strict_json(d['response_json']) if 'response_json' in d else d['response']
            if action == 'propose':
                return jsonify(proposals(response,d['text'],d['version']))
            obs=veritas_observation(response,d['text'],d['version'])
            return jsonify({'diagnostic':obs,'probability_impact':None,'external_verification':False})
        if action == 'assess':
            data=d.get('dataset') if not d.get('use_demo') else _fixture('forecast_sensor_demo.json')
            _limit(data['catalog'],MAX_SENSOR_SOURCES,'sensor sources')
            _limit(data['cases'],MAX_SENSOR_CASES,'sensor cases')
            _limit(data['observations'],MAX_SENSOR_OBSERVATIONS,'sensor observations')
            model=Dataset(data)
            # Built-in synthetic example preselects the first test, never a real forecast.
            case=d.get('case_id') or (next(r['id'] for r in model.ordered if r['phase']=='test') if d.get('use_demo') else '')
            row=model.predict(case)
            return jsonify({'candidate':row,'sha256':digest(row),'production_authority':False})
        d=_decode_bundle(d)
        p,_,latest=_context(d)
        if action == 'inspect':
            return jsonify({'view':_view(d),'bundle_json':_wire({'snapshot':d['snapshot'],'chain':d['chain']})})
        # No client-controlled as-of for real forecasts; historical imports read-only.
        if p['spec']['mode'] != 'prospective':
            raise ValueError('historical and synthetic imports are read-only; use the built-in report.')
        at=_clock()
        if utc(latest)>utc(at):
            raise ValueError('forecast checkpoint lies in the future')
        if action == 'revise':
            if len(d['chain'])>=MAX_REVISIONS:
                raise ValueError('preview revision limit reached')
            _patch_bounds(d['patch'])
            chain=revise(d['snapshot'],d['expected_base'],d['chain'],d['expected_head'],d['patch'],at)
            return jsonify(_bundle(d['snapshot'],chain,chain[-1]['sha256']))
        if action == 'score':
            _limit(d['resolutions'],MAX_QUESTIONS,'resolutions')
            report=score_revisions(d['snapshot'],d['expected_base'],d['chain'],d['expected_head'],d['resolutions'],at)
            return jsonify({'report':report,'sha256':digest(report),'report_json':_wire({'report':report,'sha256':digest(report),'resolutions':d['resolutions']})})
        abort(404)
    except (ValueError, KeyError, TypeError, ArithmeticError, AttributeError, RecursionError, UnicodeError, StopIteration) as e:
        return jsonify(error=str(e)[:320] or 'Invalid forecast input'),400
    finally:
        _LOCK.release()
