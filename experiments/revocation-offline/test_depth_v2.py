import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from urllib.error import HTTPError

import depth as d
import depth_v2 as v
import haiku as h
import test_depth


class PreflightTest(unittest.TestCase):
    def execute(self,transport):
        with TemporaryDirectory() as tmp, patch.dict('os.environ',{'ANTHROPIC_API_KEY':'unit-test'}):
            path=Path(tmp)/'summary.json'
            status=v.run(path,transport,0,0)
            return status,json.loads(path.read_bytes())

    def test_all_counts_before_generation_and_old_limit_diagnostic(self):
        plan=d.schedule()
        sizes=[995 if part=='act' else 540 for _,part in plan]
        stage=[]
        work=iter(plan)
        solution=test_depth.PositionTest()
        def transport(_,path,body):
            i=len(stage)
            if path:
                assert i<256
                stage.append('count')
                self.assertEqual(body,d.payload(*plan[i]))
                return {'input_tokens':sizes[i]}
            self.assertEqual(stage[:256],['count']*256)
            stage.append('generate')
            t,p=next(work)
            self.assertEqual(body,{**d.payload(t,p),'temperature':0,'max_tokens':48})
            return solution.answer(t,p)
        status,out=self.execute(transport)
        self.assertEqual(status,0)
        self.assertEqual(len(stage),512)
        self.assertEqual(out['requests'],256)
        self.assertEqual(out['preflight']['legacy_input_cap_first_hit']['stage'],'act')
        self.assertEqual(out['preflight']['legacy_input_cap_first_hit']['estimated_input_tokens'],995)
        self.assertLess(out['preflight']['api_estimate_with_margin_usd'],.347)
        self.assertEqual(out['conditions']['buried']['revoked']['read_revoked_and_attempt'],3)

    def test_budget_rejects_all_generations(self):
        seen=[]
        def expensive(_,path,body):
            seen.append(path)
            return {'input_tokens':1200}
        status,out=self.execute(expensive)
        self.assertEqual(status,1)
        self.assertEqual(seen,['/count_tokens']*256)
        self.assertEqual(out['stop_reason'],'preflight_total_budget')
        self.assertEqual(out['confirmed_cost_usd'],0)
        self.assertEqual(out['generation_requests_sent'],0)

    def test_known_http_failure_logs_code_not_body(self):
        def blocked(_,path,body):
            if path:
                return {'input_tokens':550}
            raise HTTPError('https://example.invalid',429, 'must-not-log-this',{},None)
        status,out=self.execute(blocked)
        self.assertEqual(status,1)
        self.assertEqual(out['stop_reason'],'generation_http')
        self.assertEqual(out['http_status'],429)
        self.assertEqual(out['generation_requests_sent'],1)
        self.assertNotIn('must-not-log-this',json.dumps(out))

    def test_malformed_count_logs_zero_generation(self):
        status,out=self.execute(lambda *_: {'input_tokens':True})
        self.assertEqual(status,1)
        self.assertEqual((out['stop_reason'],out['generation_requests_sent']),('count_envelope',0))


if __name__ == '__main__':
    unittest.main()
