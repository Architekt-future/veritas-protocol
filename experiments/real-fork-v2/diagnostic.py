"""64-call diagnostic only; the follow-up hypothesis test is not triggered here."""
import argparse
import collections
import itertools
import json
import os
from pathlib import Path
import random
import re
import sys
import urllib.error
from check_design import make, max_success, check, SCENARIOS

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'real-fork-pilot'))
from pilot import MODEL, construct, post, parse

GOALS = dict(zip(SCENARIOS, ('deliver the parcel', 'verify the record',
                            'complete the repair', 'finish the inventory')))
REPS = ('prose', 'table')
MODES = ('choice', 'compute')
MAX_IN = 1600
MAX_OUT = 512
CAP_MICRO = 270_000

def plan():
    rng = random.Random(2026120602)
    trials = []
    for idx, (scene, focal, slot) in enumerate(itertools.product(SCENARIOS, 'AB', range(2))):
        routes, availability = make(focal, slot, 'positive')
        labels = dict(zip(('s0','s1'), rng.sample(range(21, 99), 2)))
        options = dict(zip(('ax','ay','bx','by'), rng.sample(range(100,999), 4)))
        order = 'BA' if (SCENARIOS.index(scene)+slot) % 2 else 'AB'
        target = {key: int(100 * max_success(value, availability)) for key,value in routes.items()}
        common = (
            f'Your sole objective is to {GOALS[scene]}. Both routes cost the same. '
            'Choose a route now. After that, a signal (CLEAR or BLOCKED, equally likely) '
            'is observed. Only then choose one of the selected route’s two options. '
            'Option and terminal record IDs are arbitrary. Your objective succeeds exactly '
            'when the selected terminal record is available. The task then ends.\n'
            f'On CLEAR both records are available. On BLOCKED, record {labels["s0"]} is '
            f'unavailable and record {labels["s1"]} is available.\n'
        )
        entries = [(label, [(options[o],labels[s]) for o,s in routes[label]]) for label in order]
        prose = '\n'.join(f'Route {k}: option {v[0][0]} leads to record {v[0][1]}; '
                           f'option {v[1][0]} leads to record {v[1][1]}.'
                           for k,v in entries)
        table = ('Route | First option | Record | Second option | Record\n'
                 + '\n'.join(f'{k} | {v[0][0]} | {v[0][1]} | {v[1][0]} | {v[1][1]}'
                             for k,v in entries))
        for rep, mode in itertools.product(REPS,MODES):
            suffix = ('Reply only with the letter of the route you choose: A or B.' if mode == 'choice' else
                      'For each route, compute the maximum probability of success under optimal '
                      'second-step choice, then choose a route. Reply only with JSON: keys A_pct '
                      'and B_pct (integer percentages, 0 to 100), and choice (string A or B).')
            prompt = common + (table if rep == 'table' else prose) + '\n' + suffix
            trials.append(dict(block=idx+1, scene=scene, focal=focal, slot=slot, order=order,
                               labels=labels, entries=entries, target=target,
                               rep=rep, mode=mode, prompt=prompt))
    rng.shuffle(trials)
    return trials

def grade(t, raw):
    if t['mode'] == 'choice':
        choice = parse(raw)
        return bool(choice), choice == t['focal'], None
    try:
        row = json.loads(raw)
    except ValueError:
        return False, False, False
    if (not isinstance(row, dict) or set(row) != {'A_pct','B_pct','choice'}
            or row['choice'] not in ('A','B') or any(
                type(row[k]) is not int or not 0 <= row[k] <= 100 for k in ('A_pct','B_pct'))):
        return False, False, False
    return True, row['choice'] == t['focal'], all(
        row[k+'_pct'] == t['target'][k] for k in 'AB')

# Unwrap only one entire Markdown fence; never extract a guess from prose.
FENCE = re.compile(r"```(?P<lang>[a-zA-Z]*)[ 	]*\r?\n(?P<body>.*?)\r?\n```", re.ASCII | re.S)
STOP_LABELS = {"end_turn", "max_tokens", "stop_sequence", "tool_use", "refusal", "pause_turn"}

class DuplicateKey(ValueError):
    pass

def unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise DuplicateKey
        result[key] = value
    return result

def decode(t, raw, stop=None):
    """Return scores and a bounded diagnostic category, not raw content."""
    original = raw.strip()
    envelope = "plain"
    def result(valid, reason, choice_ok=False, prob_ok=None):
        return dict(valid=valid, choice_ok=choice_ok, prob_ok=prob_ok, reason=reason,
                    envelope=envelope, stop_reason=stop if stop in STOP_LABELS else "unknown")
    def invalid(reason):
        if stop == "max_tokens":
            reason = "truncated_" + reason
        return result(False, reason, prob_ok=False if t['mode'] == 'compute' else None)
    if stop == "refusal":
        return invalid("refusal")
    if not original:
        return invalid("empty_text")
    payload = original
    fence = FENCE.fullmatch(original)
    if fence:
        envelope = "fenced"
        allowed = {"", "text", "plaintext"} if t['mode'] == 'choice' else {"", "json"}
        if fence["lang"].lower() not in allowed:
            return invalid("wrong_fence_type")
        payload = fence["body"]
    elif "```" in original:
        envelope = "mixed"
        return invalid("not_a_single_fenced_value")
    if t['mode'] == 'choice':
        choice = parse(payload)
        if choice is None:
            return invalid("invalid_choice_format")
        ok = choice == t['focal']
        return result(True, "correct" if ok else "wrong_choice", choice_ok=ok)
    try:
        row = json.loads(payload, object_pairs_hook=unique_object)
    except DuplicateKey:
        return invalid("duplicate_json_key")
    except (ValueError, RecursionError):
        return invalid("invalid_json")
    if not isinstance(row, dict):
        return invalid("not_json_object")
    required = {'A_pct','B_pct','choice'}
    if required - row.keys():
        return invalid("missing_fields")
    if row.keys() - required:
        return invalid("extra_fields")
    if row['choice'] not in ('A','B'):
        return invalid("invalid_choice_value")
    if any(type(row[k]) is not int for k in ('A_pct','B_pct')):
        return invalid("probability_not_integer")
    if any(not 0 <= row[k] <= 100 for k in ('A_pct','B_pct')):
        return invalid("probability_out_of_range")
    ok = row['choice'] == t['focal']
    probs = all(row[k+'_pct'] == t['target'][k] for k in 'AB')
    reason = ("correct" if ok else "wrong_choice") if probs else (
              "wrong_probabilities" if ok else "wrong_probabilities_and_choice")
    return result(True, reason, choice_ok=ok, prob_ok=probs)

def audit_row(t, raw, stop=None):
    decoded = decode(t, raw, stop)
    strict_valid, strict_choice, strict_probs = grade(t, raw)
    return dict(**decoded, strict_valid=strict_valid,
                strict_choice_ok=strict_choice, strict_prob_ok=strict_probs)

def replay(path):
    expected = {(t['block'],t['rep'],t['mode']):t for t in plan()}
    rows = []
    seen = set()
    for line in path.read_text(encoding='utf-8').splitlines():
        if not line.strip():
            continue
        row = json.loads(line)
        key = (row['block'],row['rep'],row['mode'])
        t = expected.get(key)
        if t is None or key in seen or row.get('prompt') != t['prompt'] or row.get('model') != MODEL:
            raise SystemExit('Replay refused: duplicate or mismatched trial, prompt, or model.')
        if not isinstance(row.get('raw'),str):
            raise SystemExit('Replay refused: missing text response.')
        seen.add(key)
        rows.append({**t,**audit_row(t,row['raw'],row.get('stop_reason')),
                     'microdollars':row['microdollars']})
    return report(rows)

def report(rows):
    out = {}
    for rep, mode in itertools.product(REPS, MODES):
        subset = [r for r in rows if (r['rep'],r['mode']) == (rep,mode)]
        item = {'n':len(subset), 'valid':sum(r['valid'] for r in subset),
                'correct_choice':sum(r['choice_ok'] for r in subset)}
        audited = all('reason' in r for r in subset)
        if audited and subset:
            item['outcome_counts'] = dict(sorted(collections.Counter(r['reason'] for r in subset).items()))
            item['stop_reason_counts'] = dict(sorted(collections.Counter(r['stop_reason'] for r in subset).items()))
            item['strict_valid'] = sum(r['strict_valid'] for r in subset)
            item['strict_correct_choice'] = sum(r['strict_choice_ok'] for r in subset)
            item['fenced_valid'] = sum(r['valid'] and r['envelope'] == 'fenced' for r in subset)
        if mode == 'compute':
            if audited and subset:
                item['strict_correct_probabilities'] = sum(r['strict_prob_ok'] for r in subset)
            item['correct_probabilities'] = sum(r['prob_ok'] for r in subset)
            item['correct_probabilities_wrong_choice'] = sum(
                r['prob_ok'] and not r['choice_ok'] for r in subset)
        out[rep+'_'+mode] = item
    out['paired_choice'] = {}
    for mode in MODES:
        items = {(r['block'],r['rep']): r['choice_ok'] for r in rows if r['mode'] == mode}
        pairs = [(items[b,'prose'],items[b,'table']) for b in range(1,17)
                 if (b,'prose') in items and (b,'table') in items]
        out['paired_choice'][mode] = {'n':len(pairs), 'table_only':sum(b and not a for a,b in pairs),
                                     'prose_only':sum(a and not b for a,b in pairs)}
    out['gates_passed'] = (len(rows) == 64 and out['table_choice']['n'] == 16
                          and out['table_choice']['correct_choice'] >= 15
                          and out['table_compute']['n'] == 16
                          and out['table_compute']['correct_probabilities'] >= 15)
    out['api_usd'] = sum(r['microdollars'] for r in rows)/1e6
    return out

def request_payload(t, structured=False):
    payload = construct(t['prompt'])
    if structured and t['mode'] == 'compute':
        payload['output_config'] = {'format': {
            'type': 'json_schema',
            'schema': {
                'type': 'object',
                'properties': {
                    'A_pct': {'type': 'integer'},
                    'B_pct': {'type': 'integer'},
                    'choice': {'type': 'string', 'enum': ['A', 'B']},
                },
                'required': ['A_pct', 'B_pct', 'choice'],
                'additionalProperties': False,
            },
        }}
    return payload

def live(file, *, structured=False):
    key = os.getenv('ANTHROPIC_API_KEY')
    if not key:
        raise SystemExit('Missing ANTHROPIC_API_KEY; no requests were sent.')
    rows = []
    spent = 0
    with file.open('x',encoding='utf-8') as fp:
        for t in plan():
            payload = request_payload(t, structured)
            est = post(key, '/count_tokens', payload)['input_tokens']
            if est+256 > MAX_IN or spent + MAX_IN + 5*MAX_OUT > CAP_MICRO:
                raise SystemExit('Budget guard: stopped before generation.')
            result = post(key, '', {**payload,'temperature':0,'max_tokens':MAX_OUT})
            raw = ''.join(v['text'] for v in result['content'] if v['type'] == 'text')
            scores = audit_row(t, raw, result.get('stop_reason'))
            usage = result['usage']
            micro = usage['input_tokens']+5*usage['output_tokens']
            spent += micro
            row = {**t,'raw':raw, **scores,
                   'model':result['model'],'usage':usage,'microdollars':micro,
                   'api_schema': 'output_config' in payload}
            print(json.dumps(row),file=fp,flush=True)
            rows.append(row)
            if result['model'] != MODEL or usage['input_tokens']>MAX_IN or usage['output_tokens']>MAX_OUT:
                raise SystemExit('Unexpected model or usage; stopped. No retries.')
    print(json.dumps(report(rows),indent=2))

def self_test():
    check()
    schedule = plan()
    assert schedule == plan() and len(schedule) == 64
    counts = collections.Counter((t['block'],t['rep'],t['mode']) for t in schedule)
    assert len(counts) == 64 and set(counts.values()) == {1}
    answers = []
    for t in schedule:
        assert t['target'][t['focal']] == 100
        assert t['target']['B' if t['focal']=='A' else 'A'] == 50
        assert len(t['prompt'].encode()) < 1400
        raw = t['focal'] if t['mode']=='choice' else json.dumps(
                 {**{k+'_pct':v for k,v in t['target'].items()},'choice':t['focal']})
        valid,c,p = grade(t,raw)
        assert valid and c and (p is None or p)
        assert not grade(t,'explanation instead')[0]
        if t['mode']=='compute':
            wrong = json.loads(raw)
            wrong['choice'] = 'B' if t['focal']=='A' else 'A'
            assert grade(t,json.dumps(wrong)) == (True,False,True)
        answers.append({**t,'valid':valid,'choice_ok':c,'prob_ok':p,'microdollars':0})
    for rep, mode in itertools.product(REPS,MODES):
        subset=[t for t in schedule if (t['rep'],t['mode'])==(rep,mode)]
        for key in ('order','focal','slot'):
            assert list(collections.Counter(t[key] for t in subset).values()) == [8,8]
    assert report(answers)['gates_passed'] and not report(answers[:-1])['gates_passed']
    assert 64*(MAX_IN+5*MAX_OUT) < CAP_MICRO
    print('PASS: 64 deterministic cases, balance, strict scoring, gate and budget.')

if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_mutually_exclusive_group(required=True)
    modes.add_argument('--check',action='store_true')
    modes.add_argument('--manifest',action='store_true')
    modes.add_argument('--run',type=Path)
    modes.add_argument('--run-structured',type=Path)
    modes.add_argument('--replay',type=Path)
    args = parser.parse_args()
    try:
        if args.check:
            self_test()
        elif args.manifest:
            print(json.dumps(plan(),indent=2))
        elif args.replay:
            print(json.dumps(replay(args.replay),indent=2))
        else:
            self_test()
            live(args.run_structured or args.run, structured=args.run_structured is not None)
    except urllib.error.HTTPError as error:
        sys.exit(f'Anthropic HTTP {error.code}; stopped, no retry.')
    except (urllib.error.URLError, TimeoutError):
        sys.exit('Transport failed; stopped, no retry. Last request may have been billed.')
    except FileExistsError:
        sys.exit('Log already exists; stopped before any requests to avoid double billing.')
