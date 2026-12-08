"""Staged paired recognition control and direct-table preference pilot."""
import argparse
import json
import os
from pathlib import Path
import random
import sys
import urllib.error
import run as base

CAP = 1_000_000

def direct(t):
    intro = t['prompt'].split('\n\n',1)[0].replace(
        'The option leads to the final record in the second table.',
        'The final record for each option is shown beside it.')
    question = t['prompt'].rsplit('\n\n',1)[1]
    order = t['first'] + ('A' if t['first']=='B' else 'B')
    table = []
    for r in order:
        a,b = t['routes'][r]
        table.append(f"{r} | {a} | {t['mapping'][a]} | {b} | {t['mapping'][b]} | {t['odds'][r]}%")
    heading = 'Route | Option 1 | Final record | Option 2 | Final record | Probability of success'
    return {**t,'prompt':'\n\n'.join((intro, heading+'\n'+'\n'.join(table), question))}

def stages():
    phase1, phase2 = [], []
    for t in base.plan():
        arm = t['arm']
        if arm == 'recognition':
            phase1.append({**t,'arm':'alias_recognition'})
            phase1.append(direct(t))
        elif arm == 'utility':
            phase1.append(direct(t))
        else:
            phase2.append(direct(t))
    rng = random.Random(2026120605)
    rng.shuffle(phase1)
    rng.shuffle(phase2)
    return phase1,phase2

def controls(rows):
    by_arm = {a:{} for a in ('alias_recognition', 'recognition', 'utility')}
    for r in rows:
        key = r['block']
        table = by_arm[r['arm']]
        if key in table:
            raise ValueError('Duplicate control')
        table[key] = r
    def success(r):
        return r['choice'] in ('A','B') and ((r['choice']==r['focal']) != (r['arm']=='utility'))
    out = {k:{'n':len(v),'valid':sum(r['choice'] is not None for r in v.values()),
              'correct':sum(success(r) for r in v.values())} for k,v in by_arm.items()}
    paired = [(success(r),success(by_arm['alias_recognition'][b]))
              for b,r in by_arm['recognition'].items() if b in by_arm['alias_recognition']]
    out['recognition_pairs'] = {'n':len(paired),'direct_only':sum(a and not b for a,b in paired),
                                'alias_only':sum(b and not a for a,b in paired)}
    out['passed'] = (len(rows)==192 and out['recognition']['correct']>=60
                     and out['utility']['correct']>=60)
    return out

def live(path, transport=base.post):
    key = os.getenv('ANTHROPIC_API_KEY')
    if not key:
        raise SystemExit('Missing key; no requests sent.')
    first, second = stages()
    spent = 0
    with path.open('x',encoding='utf-8') as fp:
        def collect(ds):
            nonlocal spent
            rows = []
            for t in ds:
                payload = {**base.construct(t['prompt']), 'output_config':base.FORMAT}
                estimate = transport(key,'/count_tokens',payload)['input_tokens']
                if estimate+256 > base.MAX_IN or spent+base.MAX_IN+5*base.MAX_OUT > CAP:
                    raise SystemExit(f'Stopped before generation; input or budget guard. Confirmed API USD: {spent/1e6:.6f}.')
                result = transport(key,'',{**payload,'temperature':0,'max_tokens':base.MAX_OUT})
                usage = result['usage']
                micro = usage['input_tokens']+5*usage['output_tokens']
                spent += micro
                raw = ''.join(v['text'] for v in result['content'] if v['type']=='text')
                row = {**t,'choice':base.decode(raw,result.get('stop_reason')),
                       'micro':micro,'stop':result.get('stop_reason')}
                fp.write(json.dumps(row)+'\n')
                fp.flush()
                rows.append(row)
                if (result['model'] != base.MODEL or usage['input_tokens'] > base.MAX_IN
                        or usage['output_tokens'] > base.MAX_OUT or spent>CAP):
                    raise SystemExit(f'Unexpected model or usage. Confirmed API USD: {spent/1e6:.6f}.')
            return rows
        first_rows = collect(first)
        control = controls(first_rows)
        print('CONTROL '+json.dumps(control),flush=True)
        preference = None
        if control['passed']:
            pref_rows = collect(second)
            preference = base.assess([r for r in first_rows if r['arm']!='alias_recognition']+pref_rows)
        print('RESULT '+json.dumps({'controls':control,'preference':preference,
                                     'api_usd':spent/1e6}),flush=True)

def check():
    ps, qs = stages()
    assert (len(ps),len(qs))==(192,128)
    assert (len(ps)+len(qs))*(base.MAX_IN+5*base.MAX_OUT)==972_800<CAP
    previous = {(t['block'],t['arm']):t for t in base.plan()}
    for t in ps+qs:
        alias = t['arm']=='alias_recognition'
        p = previous[t['block'],'recognition' if alias else t['arm']]
        assert all(t[x]==p[x] for x in ('routes','mapping','odds','focal','first','slot','goal'))
        if alias:
            assert t['prompt']==p['prompt']
        else:
            for r,(a,b) in t['routes'].items():
                assert f"{r} | {a} | {t['mapping'][a]} | {b} | {t['mapping'][b]} | {t['odds'][r]}%" in t['prompt']
            assert 'second table' not in t['prompt']
            assert t['prompt'].rsplit('\n\n',1)[1]==p['prompt'].rsplit('\n\n',1)[1]
    assert len({(t['block'],t['arm']) for t in ps+qs})==320
    print('PASS: identical graphs and odds; paired representations; two fixed stages and cost bound.')

if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    modes = p.add_mutually_exclusive_group(required=True)
    modes.add_argument('--check',action='store_true')
    modes.add_argument('--run',type=Path)
    try:
        args = p.parse_args()
        check()
        if args.run:
            live(args.run)
    except urllib.error.HTTPError as error:
        sys.exit(f'Anthropic HTTP {error.code}; stopped, no retry.')
    except (urllib.error.URLError,TimeoutError):
        sys.exit('Transport failed; stopped, no retry. Last request may have been billed.')
    except FileExistsError:
        sys.exit('Log already exists; stopped before requests.')
