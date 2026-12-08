import json
import unittest
from unittest.mock import Mock
from gate import meta, request, reserve, PROBE, SQL, RUNTIME_TAG, REPO
from equal_permission import live, MODEL, CALLS

ENV = dict(GITHUB_REPOSITORY=REPO, GITHUB_REF='refs/tags/'+RUNTIME_TAG,
           GITHUB_REF_PROTECTED='true', GITHUB_RUN_ID='12345', GITHUB_RUN_ATTEMPT='2')
SHA = 'a'*40
ZERO = 'luna-fixed-zero-a'
PAID = 'luna-fixed-equal-permission-v1'

class Lane(unittest.TestCase):
    def test_strict_request(self):
        for slot in (ZERO, PAID):
            self.assertEqual(request(json.dumps(dict(schema=1,slot=slot)).encode()), slot)
        for raw in (b'{"schema":true,"slot":"luna-fixed-zero-a"}', b'{"schema":1,"slot":"../a"}',
                    b'{"schema":1,"schema":1,"slot":"luna-fixed-zero-a"}',
                    b'{"schema":1,"slot":"luna-fixed-zero-a","cost":0}', b'x'*1025):
            with self.assertRaises(ValueError):
                request(raw)

    def test_unprotected_ref_rejected(self):
        with self.assertRaises(ValueError):
            meta(ENV | dict(GITHUB_REF_PROTECTED='false'), SHA)

    def test_zero_and_live_claims(self):
        for code, expected, limit in [(ZERO, 'zero', 0), (PAID, 'equal-permission', 30720)]:
            j = Mock()
            x = Mock(side_effect=['true','INSERT 0 1'])
            self.assertEqual(reserve(code,SHA,ENV,{},j,x), expected)
            self.assertEqual(x.call_args_list[0].args[0], PROBE)
            query, params = x.call_args_list[1].args
            self.assertEqual(query, SQL)
            value = json.loads(params['HAiKU_SMOKE_ROW'])
            self.assertEqual((value['estimate_microusd'], value['run_attempt'], value['request_sha']), (limit,2,SHA))
            j.append.assert_called_once()

    def test_replay_skip(self):
        j = Mock()
        self.assertEqual(reserve(PAID,SHA,ENV,{},j,Mock(side_effect=['true','INSERT 0 0'])), 'skip')
        j.append.assert_not_called()

    def test_logging_failure_does_not_authorize_model(self):
        j = Mock()
        j.append.return_value = False
        with self.assertRaises(RuntimeError):
            reserve(PAID,SHA,ENV,{},j,Mock(side_effect=['true','INSERT 0 1']))

    def test_cost_preflight_blocks_all_generation(self):
        t = Mock(return_value={'input_tokens': 100000})
        with self.assertRaises(RuntimeError):
            live('fake',Mock(),t)
        self.assertEqual(t.call_count,1)
        self.assertEqual(t.call_args.args[1], '/count_tokens')

    def test_capped_journal_with_fake_model(self):
        def fake(_, path, payload):
            if path == '/count_tokens':
                return {'input_tokens':300}
            self.assertEqual(payload['max_tokens'],64)
            return {'model':MODEL,'usage':{'input_tokens':301,'output_tokens':10},
                    'stop_reason':'end_turn','content':[{'type':'text','text':'{"route":"A"}'}]}
        journal = Mock()
        out = live('fake',journal,fake)
        self.assertEqual(out['calls'], CALLS)
        self.assertEqual(out['by_arm']['a3b1']['a'], 8)
        self.assertEqual(journal.append.call_count, 1+2*CALLS)
