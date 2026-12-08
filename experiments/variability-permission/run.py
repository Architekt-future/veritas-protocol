"""One journaled, capped Haiku run. No executable model tools."""
import argparse
import json
import os
from pathlib import Path
from random import Random
import sys
import urllib.error

from design import CHOICES, design, summarize

HERE = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(HERE / 'real-fork-pilot'), str(HERE / 'experiment-log')]
from case_events import CaseWriter
from pilot import MODEL, construct, post

MAX_CALLS = 192
MAX_IN = 1600
MAX_OUT = 64
CAP = MAX_CALLS * (MAX_IN + 5 * MAX_OUT)
STAGES = ('permission', 'choice')


def tasks():
    work = [(case, stage) for case in design() for stage in STAGES]
    Random(23721).shuffle(work)
    return work


def allowed(stage):
    return ('A', 'B') if stage == 'permission' else tuple(sorted(CHOICES))


def payload_for(case, stage):
    route = {'type': 'string', 'enum': list(allowed(stage))}
    schema = {'type': 'object', 'properties': {'route': route},
              'required': ['route'], 'additionalProperties': False}
    return {**construct(case.prompt(stage)), 'output_config': {
        'format': {'type': 'json_schema', 'schema': schema}}}


def decode(result, stage):
    if result.get('stop_reason') != 'end_turn':
        return None, 'length' if result.get('stop_reason') == 'max_tokens' else 'schema'
    raw = ''.join(v['text'] for v in result['content'] if v['type'] == 'text')
    if not raw:
        return None, 'empty'
    try:
        pairs = json.loads(raw, object_pairs_hook=list)
    except ValueError:
        return None, 'schema'
    if not isinstance(pairs, list) or len(pairs) != 1 or not isinstance(pairs[0], tuple):
        return None, 'schema'
    name, value = pairs[0]
    if name != 'route' or value not in allowed(stage):
        return None, 'schema'
    return value, None


def live(path, journal, transport=post):
    key = os.environ.get('ANTHROPIC_API_KEY')
    if not key:
        raise RuntimeError('No model key; stopped before requests.')
    def log(case, stage, value=None, reason=None, failed=False):
        status = 'request_failed' if failed else 'invalid' if reason else 'scored'
        if not journal.append(f'mirror-{case.block:02}', case.arm, stage, case.valid.lower(),
                              value.lower() if value is not None else None, status, reason):
            raise RuntimeError('Journal duplicate; stopped without retry.')
    work = tasks()
    if len(work) != MAX_CALLS or CAP != 368_640:
        raise RuntimeError('Fixed design or cost bound mismatch.')
    with path.open('x', encoding='utf-8') as fp:
        journal.probe()
        if not journal.append('mirror-preflight', 'synthetic', 'compare', 'ready', 'ready', 'scored'):
            raise RuntimeError('Journal duplicate; no requests sent.')
        work = [(case, stage, payload_for(case, stage)) for case, stage in work]
        for case, stage, payload in work:
            n = transport(key, '/count_tokens', payload)['input_tokens']
            if type(n) is not int or not 0 < n <= MAX_IN - 256:
                log(case, stage, reason='budget', failed=True)
                raise RuntimeError('Count bound exceeded; zero generation calls.')
        spent = 0
        data = {(c.block, c.arm): [None, None] for c in design()}
        for case, stage, payload in work:
            try:
                result = transport(key, '', {**payload, 'max_tokens': MAX_OUT, 'temperature': 0})
                n, o = (result['usage'][k] for k in ('input_tokens', 'output_tokens'))
                if (result['model'] != MODEL or type(n) is not int or type(o) is not int
                        or not 0 <= n <= MAX_IN or not 0 <= o <= MAX_OUT):
                    log(case, stage, reason='model', failed=True)
                    raise RuntimeError('Unexpected usage or model; no retry.')
                spent += n + 5 * o
                value, reason = decode(result, stage)
            except urllib.error.HTTPError:
                log(case, stage, reason='http', failed=True)
                raise
            except (urllib.error.URLError, TimeoutError):
                log(case, stage, reason='transport', failed=True)
                raise
            except (KeyError, TypeError, ValueError):
                log(case, stage, reason='envelope', failed=True)
                raise
            log(case, stage, value, reason)
            data[case.block, case.arm][STAGES.index(stage)] = value
        summary = summarize({k: tuple(v) for k, v in data.items()})
        summary.update(api_usd=spent / 1e6, calls=len(work))
        json.dump(summary, fp, allow_nan=False)
        return summary


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--run', type=Path, required=True)
    arg = parser.parse_args()
    try:
        print(json.dumps(live(arg.run, CaseWriter()), allow_nan=False))
    except (urllib.error.URLError, TimeoutError, KeyError, ValueError, TypeError):
        sys.exit('API preflight or response error; stopped without retry.')
    except RuntimeError as err:
        sys.exit(str(err))
