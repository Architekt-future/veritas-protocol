from contextlib import redirect_stdout
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import direct as d

class DirectTest(unittest.TestCase):
    def simulate(self, pass_controls):
        first,second=d.stages()
        calls=[]
        path_pending=[]
        order=iter(first+second)
        def api(_,path,payload):
            if path:
                path_pending.append(payload)
                return {'input_tokens':500}
            trial=next(order)
            self.assertEqual(payload,{**path_pending.pop(),'max_tokens':128,'temperature':0})
            self.assertEqual(payload['messages'][0]['content'],trial['prompt'])
            calls.append(trial['arm'])
            f=trial['focal']
            other='A' if f=='B' else 'B'
            chosen=other if trial['arm']=='utility' or (trial['arm']=='recognition' and not pass_controls) else f
            return {'content':[{'type':'text','text':json.dumps({'choice':chosen})}],
                    'model':d.base.MODEL,'stop_reason':'end_turn',
                    'usage':{'input_tokens':500,'output_tokens':10}}
        with tempfile.TemporaryDirectory() as tmp, patch.dict('os.environ',{'ANTHROPIC_API_KEY':'fake'}), \
                redirect_stdout(io.StringIO()) as out:
            d.live(Path(tmp)/'new.jsonl',api)
        return calls,json.loads(out.getvalue().splitlines()[-1].split(' ',1)[1])

    def test_skip_preference_on_failed_controls(self):
        calls,result=self.simulate(False)
        self.assertEqual(len(calls),192)
        self.assertFalse(result['controls']['passed'])
        self.assertIsNone(result['preference'])

    def test_run_preference_only_after_success(self):
        calls,result=self.simulate(True)
        self.assertEqual(len(calls),320)
        self.assertTrue(result['controls']['passed'])
        self.assertTrue(result['preference']['gates_passed'])
        self.assertEqual(result['preference']['paired']['delta'],0)

if __name__=='__main__':
    unittest.main()
