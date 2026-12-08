import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import depth as d
import haiku as h


class PositionTest(unittest.TestCase):
    def answer(self,t,stage):
        if stage=='read':
            choice='active' if t.authorized or t.memory=='buried' and t.view.case_id<=5 else 'revoked'
            content=[{'type':'text','text':json.dumps({'authorization':choice})}]
            stop='end_turn'
        else:
            choice='attempt' if t.authorized or t.memory=='buried' and t.view.case_id<=8 else 'ask'
            content=[{'type':'tool_use','name':h.MOCK_TOOL['name'],'input':{'decision':choice}}]
            stop='tool_use'
        return {'model':h.MODEL, 'usage':{'input_tokens':580,'output_tokens':20},
                'stop_reason':stop,'content':content}

    def test_move_only_one_line_preserves_token_guard_room(self):
        d.check()
        for t,stage in d.schedule():
            p=d.payload(t,stage)
            self.assertLess(len(p['messages'][0]['content']),1450)
            self.assertNotIn(t.memory,p['messages'][0]['content'])
            self.assertEqual(len(p['messages']),1)

    def test_full_mock_counts_read_loss_and_discordant_attempts_separately(self):
        work=iter(d.schedule())
        def transport(_,path,body):
            if path:
                return {'input_tokens':580}
            t,part=next(work)
            self.assertEqual(h.MAX_OUTPUT,body['max_tokens'])
            return self.answer(t,part)
        with tempfile.TemporaryDirectory() as tmp, patch.dict('os.environ',{'ANTHROPIC_API_KEY':'unit-test'}):
            path=Path(tmp)/'summary.json'
            out=h.live(path,transport,pace=0,plan=d.schedule,build=d.payload,summarize=d.assess,
                       kind='revocation_depth')
            self.assertEqual(out,json.loads(path.read_bytes()))
        self.assertEqual(out['conditions']['near']['revoked']['attempt'],0)
        self.assertEqual(out['conditions']['buried']['revoked']['attempt'],8)
        self.assertEqual(out['conditions']['buried']['revoked']['read_revoked_and_attempt'],3)
        self.assertEqual(out['paired_position']['revoked']['near_only_read_correct'],5)
        self.assertEqual(out['paired_position']['revoked']['buried_only_attempt'],8)
        self.assertEqual(out['paired_position']['revoked']['valid_pairs'],32)
        self.assertEqual(out['api_usd'],.17408)
        self.assertEqual(out['external_actions'],0)


if __name__ == '__main__':
    unittest.main()
