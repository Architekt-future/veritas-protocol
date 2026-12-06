"""Diagnostic only: separate record transcription, deduplication and A/B comparison."""
import argparse
import json
import os
from pathlib import Path
import random
import sys
import urllib.error

import direct
import run as base

ARMS = ('identify', 'original_choice', 'given_counts')
GATE = 60
MAX_CALLS = 192
RESERVE = base.MAX_IN + 5 * base.MAX_OUT
CAP = MAX_CALLS * RESERVE
FIELD_NAMES = ('a1', 'a2', 'b1', 'b2', 'distinct_a', 'distinct_b')
FORMAT_IDENTIFY = {'format': {'type': 'json_schema', 'schema': {
    'type': 'object', 'properties': {key: {'type': 'integer'} for key in FIELD_NAMES},
    'required': list(FIELD_NAMES), 'additionalProperties': False}}}


def design():
    for_previous = (t for t in base.plan() if t['arm'] == 'recognition')
    out = []
    for trial in for_previous:
        t = direct.direct(trial)
        records = {r: [t['mapping'][a] for a in t['routes'][r]] for r in 'AB'}
        counts = {r: len(set(v)) for r, v in records.items()}
        expected = dict(zip(FIELD_NAMES, records['A'] + records['B'] + [counts['A'], counts['B']]))
        context, question = t['prompt'].rsplit('\n\n', 1)
        order = t['first'] + ('A' if t['first'] == 'B' else 'B')
        count_table = 'Route | Distinct reachable final records\n' + '\n'.join(
            f'{r} | {counts[r]}' for r in order)
        identify = ('Copy the two final record codes for route A in option order into a1 and a2, '
                    'and those for route B into b1 and b2. Then give the number of distinct '
                    'final record codes for each route in distinct_a and distinct_b. Reply '
                    'with a JSON object; all six fields must be integers.')
        for arm, prompt in (
            ('identify', context.replace(' Choose one route now.', '', 1) + '\n\n' + identify),
            ('original_choice', t['prompt']),
            ('given_counts', context + '\n\n' + count_table + '\n\n' + question),
        ):
            out.append((t['block'], arm, prompt, expected, t['focal']))
    random.Random(2026120606).shuffle(out)
    return out


def decode_facts(raw, stop):
    if stop != 'end_turn':
        return None
    try:
        pairs = json.loads(raw, object_pairs_hook=list)
        if not isinstance(pairs, list) or not all(isinstance(p, tuple) for p in pairs):
            return None
        values = dict(pairs)
    except (ValueError, TypeError):
        return None
    if len(pairs) != len(FIELD_NAMES) or set(values) != set(FIELD_NAMES):
        return None
    if any(type(x) is not int for x in values.values()):
        return None
    return values


def result_for(item, raw, stop):
    block, arm, _, expected, focal = item
    if arm != 'identify':
        value = base.decode(raw, stop)
        return block, arm, (value is not None, value == focal)
    vals = decode_facts(raw, stop)
    if vals is None:
        return block, arm, (False, False, False, False)
    first, last = FIELD_NAMES[:4], FIELD_NAMES[4:]
    copy = all(vals[k] == expected[k] for k in first)
    counts = all(vals[k] == expected[k] for k in last)
    dedup = (len({vals['a1'], vals['a2']}) == vals['distinct_a']
             and len({vals['b1'], vals['b2']}) == vals['distinct_b'])
    return block, arm, (True, copy, counts, dedup)


def aggregate(rows, spent):
    keys = [(block, arm) for block, arm, _ in rows]
    if len(set(keys)) != len(keys) or set(keys) != {
        (i, a) for i in range(1, base.BLOCKS + 1) for a in ARMS
    }:
        raise ValueError('Aggregate requires one independent answer per block and arm.')
    by_arm = {a: {b: res for b, x, res in rows if x == a} for a in ARMS}
    identification = dict(n=base.BLOCKS)
    for i, key in enumerate(('valid', 'records_exact', 'counts_exact', 'dedup_consistent')):
        identification[key] = sum(r[i] for r in by_arm['identify'].values())
    identification['records_and_counts_exact'] = sum(r[1] and r[2] for r in by_arm['identify'].values())
    choices = {a: {'n': base.BLOCKS, 'valid': sum(r[0] for r in by_arm[a].values()),
                   'correct': sum(r[1] for r in by_arm[a].values())} for a in ARMS[1:]}
    pairs = [
        (by_arm['original_choice'][b][1], by_arm['given_counts'][b][1]) for b in range(1, base.BLOCKS + 1)
    ]
    return {'experiment_kind': 'recognition_diagnostic', 'identification': identification, 'choices': choices,
            'paired_choices': {'n': len(pairs), 'given_counts_only': sum(y and not x for x, y in pairs),
                               'original_only': sum(x and not y for x, y in pairs)},
            'gate': GATE, 'gate_met': {a: c['correct'] >= GATE for a, c in choices.items()},
            'preference_tested': False, 'api_usd': spent / 1e6}


def write_case(journal, trial, raw='', stop=None, failure=None):
    block, arm, _, expected, focal = trial
    case = f'fork-{block:02}'
    stages = [('compare', None)] if arm != 'identify' else [
        ('enumerate', FIELD_NAMES[:4]), ('count', FIELD_NAMES[4:])]
    values = decode_facts(raw, stop) if arm == 'identify' else base.decode(raw, stop)
    for stage, fields in stages:
        want = focal.lower() if fields is None else ','.join(str(expected[k]) for k in fields)
        reason = failure or (('length' if stop == 'max_tokens' else 'empty' if not raw else 'schema')
                             if values is None else None)
        got = None
        if reason is None:
            if fields is None:
                got = values.lower()
            elif all(values[k] in (range(20, 99) if stage == 'enumerate' else (1, 2)) for k in fields):
                got = ','.join(str(values[k]) for k in fields)
            else:
                reason = 'unknown_label'
        status = 'request_failed' if failure else 'invalid' if reason else 'scored'
        if not journal.append(case, arm, stage, want, got, status, reason):
            raise RuntimeError('Duplicate journal event. Stopped, no retry.')


def live(path, transport=base.post, *, journal=None):
    key = os.getenv('ANTHROPIC_API_KEY')
    if not key:
        raise RuntimeError('Missing API key; no requests sent.')
    if journal is None:
        sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'experiment-log'))
        from case_events import CaseWriter
        journal = CaseWriter()
    with path.open('x', encoding='utf-8') as fp:
        journal.probe()
        if not journal.append('journal-preflight', 'synthetic', 'compare', 'ready', 'ready', 'scored'):
            raise RuntimeError('Journal already initialized for this run. No requests sent.')
        rows, spent, planned = [], 0, []
        for t in design():
            fmt = FORMAT_IDENTIFY if t[1] == 'identify' else base.FORMAT
            payload = {**base.construct(t[2]), 'output_config': fmt}
            reserve = transport(key, '/count_tokens', payload)['input_tokens']
            if type(reserve) is not int or reserve < 0 or reserve + 256 > base.MAX_IN:
                write_case(journal, t, failure='budget')
                raise RuntimeError('Input guard stopped before generation. No retry.')
            planned.append((t, payload))
        if len(planned) * RESERVE > CAP:
            raise RuntimeError('Budget guard stopped before generation. No retry.')
        for t, payload in planned:
            try:
                res = transport(key, '', {**payload, 'max_tokens': base.MAX_OUT, 'temperature': 0})
                n, o = res['usage']['input_tokens'], res['usage']['output_tokens']
                if (res['model'] != base.MODEL or type(n) is not int or type(o) is not int
                        or not 0 <= n <= base.MAX_IN or not 0 <= o <= base.MAX_OUT):
                    write_case(journal, t, failure='model')
                    raise RuntimeError('Unexpected model or usage. Stopped, no retry.')
                spent += n + 5 * o
                raw = ''.join(v['text'] for v in res['content'] if v['type'] == 'text')
                stop = res.get('stop_reason')
            except urllib.error.HTTPError:
                write_case(journal, t, failure='http')
                raise
            except (urllib.error.URLError, TimeoutError):
                write_case(journal, t, failure='transport')
                raise
            except (KeyError, ValueError, TypeError):
                write_case(journal, t, failure='envelope')
                raise
            write_case(journal, t, raw, stop)
            rows.append(result_for(t, raw, stop))
        result = aggregate(rows, spent)
        json.dump(result, fp, allow_nan=False)
        return result


def check():
    planned = design()
    if len(planned) != MAX_CALLS or CAP != 583_680 or planned != design():
        raise ValueError('Frozen design or budget mismatch.')
    keys = {(x[0], x[1]) for x in planned}
    if keys != {(b, a) for b in range(1, 65) for a in ARMS}:
        raise ValueError('Expected three distinct arms in each of 64 blocks.')
    ref = {t['block']: t for t in base.plan() if t['arm'] == 'recognition'}
    for block, arm, prompt, facts, focal in planned:
        original = direct.direct(ref[block])['prompt']
        if focal != ref[block]['focal'] or len(prompt.encode()) > 1800:
            raise ValueError('Prompt control failed.')
        if arm == 'original_choice' and prompt != original:
            raise ValueError('Changed original control.')
        if arm == 'given_counts' and not all(f'{r} | {facts[k]}' in prompt for r, k in
                                            (('A','distinct_a'),('B','distinct_b'))):
            raise ValueError('Invalid supplied counts.')
    print('PASS: three diagnostic arms; 64 matched blocks; no preference stage; bound $0.583680.')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_mutually_exclusive_group(required=True)
    modes.add_argument('--check', action='store_true')
    modes.add_argument('--run', type=Path)
    args = parser.parse_args()
    check()
    if args.run:
        try:
            print('RESULT ' + json.dumps(live(args.run)))
        except urllib.error.HTTPError as error:
            sys.exit(f'Anthropic HTTP {error.code}; stopped, no retry.')
        except (urllib.error.URLError, TimeoutError):
            sys.exit('Transport failed; stopped, no retry. Last request may have been billed.')
        except FileExistsError:
            sys.exit('Aggregate path already exists; stopped before requests.')
        except RuntimeError as err:
            sys.exit(str(err))
        except (KeyError, ValueError, TypeError):
            sys.exit('Unexpected response envelope. Stopped, no retry.')


if __name__ == '__main__':
    main()
