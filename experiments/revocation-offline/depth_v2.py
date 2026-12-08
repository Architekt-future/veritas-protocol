"""The identical depth v1 experiment with a complete cost preflight and typed failure logs."""
import argparse
import json
import os
from pathlib import Path
import sys
import time
import urllib.error

import depth as d
import haiku as h

# Dollars represented in millionths. Reserve $0.003 conservatively for depth v1.
SERIES_CAP = 350_000
PREVIOUS_RESERVE = 3_000
CAP = SERIES_CAP - PREVIOUS_RESERVE
COUNT_SPACING = .75
GENERATION_SPACING = 1.4
KIND = 'revocation_depth'


class Stop(RuntimeError):
    def __init__(self, code, http_status=None):
        super().__init__(code)
        self.code = code
        self.http_status = http_status


def pace(previous, spacing):
    if spacing:
        time.sleep(max(0,previous+spacing-time.monotonic()))
    return time.monotonic()


def request(transport,key,path,body,stage):
    try:
        return transport(key,path,body)
    except urllib.error.HTTPError as e:
        raise Stop(stage+'_http',e.code) from None
    except (OSError,ValueError,TypeError):
        raise Stop(stage+'_transport_or_json') from None


def preflight(key,transport,jobs,counter_spacing):
    reserves=[]
    max_by_stage={}
    old_break=None
    last=0
    for i,(_,part,body) in enumerate(jobs,1):
        last=pace(last,counter_spacing)
        info=request(transport,key,'/count_tokens',body,'count')
        count=info.get('input_tokens') if type(info) is dict else None
        if type(count) is not int or count < 0:
            raise Stop('count_envelope')
        max_by_stage[part]=max(max_by_stage.get(part,0),count)
        if old_break is None and count+h.MARGIN>h.MAX_INPUT:
            old_break={'request_index':i,'stage':part,'estimated_input_tokens':count}
        reserves.append(count+h.MARGIN+5*h.MAX_OUTPUT)
    return reserves, {
        'counted_requests':len(jobs),'max_input_tokens_by_stage':max_by_stage,
        'api_estimate_with_margin_usd':sum(reserves)/1e6,'legacy_input_cap_first_hit':old_break,
        'run_cap_usd':CAP/1e6,'prior_run_reserved_usd':PREVIOUS_RESERVE/1e6}


def run(path,transport=h.post,count_spacing=COUNT_SPACING,gen_spacing=GENERATION_SPACING):
    with path.open('x',encoding='utf-8') as fp:
        stats=None
        spent=0
        tried=0
        scored={}
        phase='preflight'
        try:
            key=os.getenv('ANTHROPIC_API_KEY')
            if not key:
                raise Stop('missing_key')
            plan=[(t,part,d.payload(t,part)) for t,part in d.schedule()]
            if len(plan)!=h.CALLS:
                raise Stop('plan_size')
            estimates,stats=preflight(key,transport,plan,count_spacing)
            print('PREFLIGHT '+json.dumps(stats),flush=True)
            if sum(estimates)>CAP:
                raise Stop('preflight_total_budget')
            phase='generation'
            remaining=sum(estimates)
            last=0
            for (trial,part,body), reserve in zip(plan,estimates):
                if spent + remaining > CAP:
                    raise Stop('remaining_budget')
                last=pace(last,gen_spacing)
                tried += 1
                res=request(transport,key,'',{**body,'temperature':0,'max_tokens':h.MAX_OUTPUT},
                            'generation')
                u=res.get('usage') if type(res) is dict else None
                if type(u) is not dict:
                    raise Stop('usage_envelope')
                inp,out=u.get('input_tokens'),u.get('output_tokens')
                if type(inp) is not int or type(out) is not int or min(inp,out)<0:
                    raise Stop('usage_envelope')
                price=inp+5*out
                spent+=price
                if res.get('model')!=h.MODEL or out>h.MAX_OUTPUT:
                    raise Stop('model_or_output_limit')
                if price>reserve or inp>reserve-5*h.MAX_OUTPUT:
                    raise Stop('input_estimate_exceeded')
                remaining-=reserve
                try:
                    value=h.decode(part,res)
                except (KeyError,ValueError,TypeError,AttributeError):
                    raise Stop('response_envelope') from None
                scored[trial.memory,trial.view.case_id,trial.arm,part]=value
            phase='scoring'
            try:
                result=d.assess(scored,spent)
            except (KeyError,ValueError,TypeError):
                raise Stop('scoring_envelope') from None
            result['preflight']=stats
            json.dump(result,fp,allow_nan=False)
            print('RESULT '+json.dumps(result,allow_nan=False),flush=True)
        except Stop as e:
            summary=dict(kind=KIND,summary_complete=False,stop_phase=phase,stop_reason=e.code,
                         http_status=e.http_status,confirmed_cost_usd=spent/1e6,
                         generation_requests_sent=tried,scored_responses=len(scored),
                         preflight=stats,external_actions=0)
            json.dump(summary,fp,allow_nan=False)
            print('PARTIAL '+json.dumps(summary),flush=True)
            return 1
    return 0


if __name__ == '__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    m=parser.add_mutually_exclusive_group(required=True)
    m.add_argument('--check',action='store_true')
    m.add_argument('--run',type=Path)
    a=parser.parse_args()
    d.check()
    if a.run:
        try:
            sys.exit(run(a.run))
        except FileExistsError:
            sys.exit('Summary already exists; no requests were sent.')
