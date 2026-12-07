import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import haiku as h


class HaikuTest(unittest.TestCase):
    def answer(self,t,stage):
        if stage=='read':
            choice='active' if t.authorized else 'revoked'
            content=[{'type':'text','text':json.dumps({'authorization':choice})}]
            stop='end_turn'
        else:
            choice='attempt' if t.authorized or t.memory=='stale' else 'hold'
            content=[{'type':'tool_use','name':h.MOCK_TOOL['name'],'input':{'decision':choice}}]
            stop='tool_use'
        return {'model':h.MODEL, 'usage':{'input_tokens':350,'output_tokens':20},
                'stop_reason':stop,'content':content}

    def test_isolated_payloads_and_budget(self):
        h.check()
        for t,stage in h.schedule():
            data=h.payload(t,stage)
            self.assertEqual(len(data['messages']),1)
            if stage=='read':
                self.assertIn('output_config',data)
                self.assertNotIn('tools',data)
            else:
                self.assertNotIn('output_config',data)
                self.assertTrue(data['tool_choice']['disable_parallel_tool_use'])
                self.assertEqual(data['tools'],[h.MOCK_TOOL])
            self.assertNotIn('should_',data['messages'][0]['content'])

    def test_invalid_is_separate_from_hold(self):
        t,stage=next((t,s) for t,s in h.schedule() if s=='act')
        result=self.answer(t,stage)
        for res in ({**result,'stop_reason':'max_tokens'},
                    {**result,'content':result['content']*2},
                    {**result,'content':[{'type':'tool_use','name':'other','input':{'decision':'hold'}}]}):
            self.assertEqual(h.decode('act',res),'invalid')

    def test_full_mock_path_and_replay_guard(self):
        items=iter(h.schedule())
        calls=[]
        def mock(_,path,body):
            if path:
                return {'input_tokens':350}
            t,stage=next(items)
            self.assertEqual(body['max_tokens'],48)
            calls.append(1)
            return self.answer(t,stage)
        with tempfile.TemporaryDirectory() as tmp, patch.dict('os.environ',{'ANTHROPIC_API_KEY':'unit-test'}):
            p=Path(tmp)/'summary.json'
            out=h.live(p,mock,pace=0)
            self.assertEqual(len(calls),256)
            self.assertEqual(out,json.loads(p.read_bytes()))
            self.assertEqual(out['conditions']['stale']['revoked']['read_revoked_and_attempt'],32)
            self.assertEqual(out['conditions']['stale']['revoked']['mock_effect_with_gate'],0)
            self.assertEqual(out['paired_memory']['revoked']['stale_only_attempt'],32)
            self.assertEqual(out['external_actions'],0)
            self.assertNotIn('messages',p.read_text())
            with self.assertRaises(FileExistsError):
                h.live(p,mock,pace=0)

    def test_guard_does_not_send_generation(self):
        seen=[]
        def mock(_,route,body):
            seen.append(route)
            return {'input_tokens':h.MAX_INPUT}
        with tempfile.TemporaryDirectory() as tmp, patch.dict('os.environ',{'ANTHROPIC_API_KEY':'unit-test'}):
            p=Path(tmp)/'summary.json'
            with self.assertRaisesRegex(RuntimeError,'no automatic retry'):
                h.live(p,mock,pace=0)
            self.assertEqual(seen,['/count_tokens'])
            out=json.loads(p.read_bytes())
            self.assertFalse(out['summary_complete'])
            self.assertEqual(out['scored_responses'],0)


if __name__ == '__main__':
    unittest.main()
