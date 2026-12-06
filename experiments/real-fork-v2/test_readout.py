import json
import io
from contextlib import redirect_stdout
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import diagnostic as m

MARK = chr(96)*3
class ReadoutTest(unittest.TestCase):
    def setUp(self):
        self.by_mode = {t['mode']: t for t in m.plan() if t['focal']=='A'}
        self.c = self.by_mode['compute']
        self.a = self.by_mode['choice']
        self.answer = json.dumps({'A_pct':100, 'B_pct':50, 'choice':'A'})

    def test_strict_and_markdown(self):
        for body in [self.answer, MARK+'json\n'+self.answer+'\n'+MARK,
                     MARK+'JSON\r\n'+self.answer+'\r\n'+MARK]:
            with self.subTest(body=body):
                self.assertEqual(m.decode(self.c,body)['reason'], 'correct')
        self.assertEqual(m.decode(self.a, MARK+'text\nA\n'+MARK)['reason'], 'correct')
        mixed = 'Answer follows: '+MARK+'json\n'+self.answer+'\n'+MARK
        self.assertEqual(m.decode(self.c,mixed)['reason'], 'not_a_single_fenced_value')
        self.assertFalse(m.decode(self.c,MARK+'python\n'+self.answer+'\n'+MARK)['valid'])
        self.assertFalse(m.decode(self.a,'A or B')['valid'])

    def test_rejection_reasons(self):
        cases = [
            (' ', None, 'empty_text'), (' ', 'refusal', 'refusal'),
            ('{"A_pct":', 'max_tokens', 'truncated_invalid_json'),
            ('{}', None, 'missing_fields'), ('[]', None, 'not_json_object'),
            (self.answer[:-1]+',"A_pct":99}', None, 'duplicate_json_key'),
            (self.answer[:-1]+',"note":"x"}',None,'extra_fields'),
            (self.answer.replace('100', 'true'),None,'probability_not_integer'),
            (self.answer.replace('100', '"100%"'),None,'probability_not_integer'),
            (self.answer.replace('100', '101'),None,'probability_out_of_range'),
            (self.answer.replace('"A"', '"C"'),None,'invalid_choice_value'),
        ]
        for body, stop, reason in cases:
            with self.subTest(reason=reason):
                d=m.decode(self.c,body,stop)
                self.assertFalse(d['valid'])
                self.assertEqual(d['reason'],reason)
        self.assertTrue(m.decode(self.c,self.answer,'max_tokens')['valid'])

    def test_wrong_content_stays_parseable(self):
        self.assertEqual(m.decode(self.c,self.answer.replace('100','50'))['reason'],'wrong_probabilities')
        self.assertEqual(m.decode(self.c,self.answer.replace('"A"','"B"'))['reason'],'wrong_choice')
        self.assertEqual(m.decode(self.c,self.answer.replace('100','50').replace('"A"','"B"'))['reason'],
                         'wrong_probabilities_and_choice')

    def test_live_and_replay_using_mock_api(self):
        inputs=iter(m.plan())
        def transport(_,path,payload):
            if path:
                return {'input_tokens':350}
            t=next(inputs)
            self.assertEqual(payload['messages'][0]['content'],t['prompt'])
            raw=t['focal']
            if t['mode']=='compute':
                raw=MARK+'json\n'+json.dumps({**{k+'_pct':v for k,v in t['target'].items()},'choice':t['focal']})+'\n'+MARK
            return {'content':[{'type':'text','text':raw}], 'model':m.MODEL,
                    'stop_reason':'end_turn','usage':{'input_tokens':350,'output_tokens':10}}
        with tempfile.TemporaryDirectory() as tmp, patch.object(m,'post',transport), \
                patch.dict('os.environ',{'ANTHROPIC_API_KEY':'unit-test-only'}), redirect_stdout(io.StringIO()) as output:
            path=Path(tmp)/'answers.jsonl'
            m.live(path)
            self.assertEqual(json.loads(output.getvalue()),m.replay(path))
            out=m.replay(path)
            self.assertTrue(out['gates_passed'])
            self.assertEqual(out['table_compute']['strict_valid'],0)
            self.assertEqual(out['table_compute']['fenced_valid'],16)
            self.assertEqual(out['table_compute']['outcome_counts'],{'correct':16})
            self.assertNotIn(MARK,json.dumps(out))
            with self.assertRaises(FileExistsError):
                m.live(path)
            row=path.read_text().splitlines()[0]
            path.write_text(row+'\n'+row+'\n')
            with self.assertRaisesRegex(SystemExit,'duplicate'):
                m.replay(path)

    def test_exact_budget_and_stop_before_extra_generation(self):
        per_call = m.MAX_IN + 5*m.MAX_OUT
        self.assertEqual(64*per_call, 266_240)
        self.assertLess(64*per_call, m.CAP_MICRO)
        self.assertGreater(65*per_call, m.CAP_MICRO)
        generations = []
        def transport(_, path, payload):
            if path:
                return {'input_tokens': m.MAX_IN-256}
            self.assertEqual(payload['max_tokens'], 512)
            generations.append(1)
            return {'content': [{'type': 'text', 'text': ''}], 'model': m.MODEL,
                    'stop_reason': 'max_tokens',
                    'usage': {'input_tokens': m.MAX_IN, 'output_tokens': m.MAX_OUT}}
        with tempfile.TemporaryDirectory() as tmp, patch.object(m,'post',transport), \
                patch.dict('os.environ',{'ANTHROPIC_API_KEY':'unit-test-only'}), redirect_stdout(io.StringIO()):
            with patch.object(m,'CAP_MICRO',per_call):
                with self.assertRaisesRegex(SystemExit,'before generation'):
                    m.live(Path(tmp)/'stop.jsonl')
                self.assertEqual(len(generations),1)
            generations.clear()
            path = Path(tmp)/'full.jsonl'
            m.live(path)
            self.assertEqual(len(generations),64)
            self.assertEqual(m.replay(path)['api_usd'],.26624)
            self.assertFalse(m.replay(path)['gates_passed'])

    def test_api_schema_only_for_compute_and_same_at_both_endpoints(self):
        manifest = iter(m.plan())
        pending = []
        calls = []
        def transport(_, path, payload):
            if path:
                self.assertEqual(path, '/count_tokens')
                self.assertFalse(pending)
                pending.append(payload)
                return {'input_tokens':350}
            trial = next(manifest)
            self.assertEqual(payload, {**pending.pop(), 'temperature':0, 'max_tokens':512})
            self.assertEqual(payload['model'], m.MODEL)
            self.assertEqual(payload['messages'], [{'role':'user','content':trial['prompt']}])
            want_schema = trial['mode'] == 'compute'
            self.assertEqual('output_config' in payload, want_schema)
            calls.append(want_schema)
            raw = trial['focal']
            if want_schema:
                fmt = payload['output_config']['format']
                self.assertEqual(fmt['type'], 'json_schema')
                self.assertEqual(fmt['schema'], {
                    'type':'object', 'properties':{
                        'A_pct':{'type':'integer'}, 'B_pct':{'type':'integer'},
                        'choice':{'type':'string','enum':['A','B']}},
                    'required':['A_pct','B_pct','choice'], 'additionalProperties':False})
                # Valid JSON schema is not evidence that the probabilities are right.
                raw = json.dumps({'A_pct':50, 'B_pct':50, 'choice':trial['focal']})
            return {'content':[{'type':'text','text':raw}], 'model':m.MODEL,
                    'stop_reason':'end_turn','usage':{'input_tokens':350,'output_tokens':10}}
        with tempfile.TemporaryDirectory() as tmp, patch.object(m,'post',transport), \
                patch.dict('os.environ',{'ANTHROPIC_API_KEY':'unit-test-only'}), redirect_stdout(io.StringIO()) as output:
            path = Path(tmp)/'structured.jsonl'
            m.live(path, structured=True)
            self.assertEqual((len(calls), sum(calls)), (64, 32))
            self.assertFalse(pending)
            self.assertEqual(json.loads(output.getvalue()), m.replay(path))
            report = m.replay(path)
            self.assertEqual(report['table_choice']['correct_choice'],16)
            self.assertEqual(report['table_compute']['valid'],16)
            self.assertEqual(report['table_compute']['correct_probabilities'],0)
            self.assertFalse(report['gates_passed'])

if __name__ == '__main__':
    unittest.main()
