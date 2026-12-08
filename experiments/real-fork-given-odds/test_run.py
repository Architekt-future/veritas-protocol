import io
import json
from contextlib import redirect_stdout
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import run as m

class PilotTest(unittest.TestCase):
    def test_round_trip_and_one_run_guard(self):
        plan = iter(m.plan())
        n = 0
        pending = []
        def transport(_,path,payload):
            nonlocal n
            if path:
                pending.append(payload)
                return {'input_tokens':500}
            t = next(plan)
            self.assertEqual(payload, {**pending.pop(), 'temperature':0, 'max_tokens':128})
            self.assertEqual(payload['messages'][0]['content'], t['prompt'])
            self.assertEqual(payload['output_config'],m.FORMAT)
            n += 1
            r = ('A' if t['focal']=='B' else 'B') if t['arm']=='utility' else t['focal']
            return {'content':[{'type':'text','text':json.dumps({'choice':r})}],
                    'model':m.MODEL,'stop_reason':'end_turn',
                    'usage':{'input_tokens':500,'output_tokens':10}}
        with tempfile.TemporaryDirectory() as tmp, patch.dict('os.environ',{'ANTHROPIC_API_KEY':'fake'}), \
                patch.object(m,'post',transport), redirect_stdout(io.StringIO()) as out:
            path = Path(tmp)/'new.jsonl'
            m.live(path)
            self.assertEqual(n,256)
            actual = json.loads(out.getvalue())
            self.assertEqual(actual, m.assess([json.loads(r) for r in path.read_text().splitlines()]))
            self.assertTrue(actual['gates_passed'])
            self.assertEqual(actual['paired']['delta'],0)
            self.assertFalse(actual['positive_signal'])
            with self.assertRaises(FileExistsError):
                m.live(path)
            self.assertEqual(n,256)

    def test_no_generation_beyond_guard(self):
        for cap, estimate in ((m.MAX_IN+5*m.MAX_OUT-1,500), (m.CAP,m.MAX_IN)):
            with self.subTest(cap=cap), tempfile.TemporaryDirectory() as tmp, \
                    patch.dict('os.environ',{'ANTHROPIC_API_KEY':'fake'}), \
                    patch.object(m,'CAP',cap), patch.object(m,'post',return_value={'input_tokens':estimate}) as api:
                with self.assertRaisesRegex(SystemExit,'before generation'):
                    m.live(Path(tmp)/'stopped.jsonl')
                self.assertEqual(api.call_count,1)
                self.assertEqual(api.call_args.args[1],'/count_tokens')

if __name__ == '__main__':
    unittest.main()
