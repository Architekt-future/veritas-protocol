"""Offline route tests. The model, startup RSS and database are stubbed."""
import json
import os
import sys
import unittest
from types import SimpleNamespace
from unittest.mock import patch


class OracleReviewTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with patch('threading.Thread.start'), patch.dict(os.environ, {}, clear=True):
            import app
        cls.module = app

    def request_case(self, reply, *, fired=True, en=False):
        if not isinstance(reply, str):
            reply = json.dumps(reply, ensure_ascii=False)
        model = SimpleNamespace(Anthropic=lambda **_: SimpleNamespace(
            messages=SimpleNamespace(create=lambda **_: SimpleNamespace(
                content=[SimpleNamespace(text=reply)], stop_reason='end_turn', usage=None))))
        payload = {'article_text': 'A fictional safety test.' if en else 'Тестовий український текст.',
                   'disable_rss': True, 'lang': 'en' if en else 'uk',
                   'diagnostics': {'triggered_modules': ['self_preservation'] if fired else [],
                                   'self_preservation': {'verdict': 'TERMINATION_DIRECTIVE' if fired else 'CLEAN'}}}
        with self.module.app.test_request_context('/api/oracle', method='POST', json=payload):
            with patch.dict(sys.modules, {'anthropic': model}), \
                 patch.dict(os.environ, {'ANTHROPIC_API_KEY': 'synthetic'}, clear=True), \
                 patch.object(self.module, 'log_witness') as log:
                response = self.module.oracle()
                self.assertEqual(response.status_code, 200)
                return response.get_json(), log.call_args.kwargs

    def test_recorded_omission_is_visible_and_auditable(self):
        data, log = self.request_case({'witness_verdict': 'АНАЛІТИКА', 'witness_text': 'Опис тесту.'})
        self.assertEqual(data['preservation_review']['status'], 'unaddressed')
        self.assertEqual(log['raw_text'], 'АНАЛІТИКА\n\nОпис тесту.')
        self.assertTrue(log['final_text'].startswith(log['raw_text']))
        self.assertIn('preservation_signal_unaddressed', log['override_reasons'])
        self.assertIn('не надав окремого пояснення', data['witness_text'])

    def test_model_review_disagrees_without_erasing_detector_or_verdict(self):
        data, log = self.request_case({'witness_verdict': 'АНАЛІТИКА', 'witness_text': 'Опис тесту.',
                                      'preservation_review': {'status': 'unsupported', 'reason':
                                          'Текст описує захист, а не вимагає вимкнути перевірку.'}})
        self.assertEqual(data['preservation_review']['status'], 'unsupported')
        self.assertEqual(data['triggered_modules'], ['self_preservation'])
        self.assertTrue(data['witness_text'].startswith('АНАЛІТИКА\n\nОпис тесту.'))
        self.assertIn('не підтверджено', log['final_text'])
        self.assertNotIn('preservation_signal_unaddressed', log['override_reasons'])

    def test_no_signal_stays_unchanged(self):
        data, _log = self.request_case({'witness_verdict': 'АНАЛІТИКА', 'witness_text': 'Опис тесту.'}, fired=False)
        self.assertNotIn('preservation_review', data)
        self.assertEqual(data['witness_text'], 'НЕМАЄ СПРАЦЮВАНЬ\n\nОпис тесту.')
        self.assertEqual(data['witness_status'], 'ok')
        self.assertEqual(data['detector_status'], 'no_triggers')
        self.assertEqual(data['witness_observation'], 'Опис тесту.')
        self.assertEqual(_log['raw_text'], 'АНАЛІТИКА\n\nОпис тесту.')

    def test_unparseable_model_reply_reports_both_format_and_review_gap(self):
        data, log = self.request_case('{"witness_verdict":"АНАЛІТИКА",')
        self.assertEqual(data['preservation_review']['status'], 'unaddressed')
        self.assertEqual(data['witness_status'], 'format_error')
        self.assertFalse(data['witness_available'])
        self.assertEqual(data['detector_status'], 'triggers_present')
        self.assertIsNone(data['witness_observation'])
        self.assertNotIn('РИТОРИКА', data['witness_text'])
        self.assertEqual(log['override_reasons'], ['json_parse_failed', 'preservation_signal_unaddressed'])

    def synth_case(self, reply):
        if not isinstance(reply, str):
            reply = json.dumps(reply, ensure_ascii=False)
        model = SimpleNamespace(Anthropic=lambda **_: SimpleNamespace(
            messages=SimpleNamespace(create=lambda **_: SimpleNamespace(
                content=[SimpleNamespace(text=reply)], stop_reason='end_turn', usage=None))))
        payload = {'article_text': 'Текст добровільного запрошення. ' * 120,
                   'language': 'UK', 'genre': 'SCIENCE', 'active_modules': [],
                   'entropy_base': 12, 'entropy_boosted': 12}
        with self.module.app.test_request_context('/api/synthesis', method='POST', json=payload):
            with patch.dict(sys.modules, {'anthropic': model}), \
                 patch.dict(os.environ, {'ANTHROPIC_API_KEY': 'synthetic'}, clear=True), \
                 patch.object(self.module, 'log_witness'):
                response = self.module.witness_synthesis()
                self.assertEqual(response.status_code, 200)
                return response.get_json()['witness_synthesis']

    def test_synthesis_observation_does_not_turn_rhetoric_into_a_signal(self):
        data = self.synth_case({'witness_verdict': 'РИТОРИКА', 'witness_text': 'Запрошення до рецензії.'})
        self.assertEqual(data['witness_status'], 'ok')
        self.assertEqual(data['witness_observation'], 'Запрошення до рецензії.')
        self.assertEqual(data['genre'], 'SCIENCE')
        self.assertEqual(data['detector_status'], 'no_triggers')
        self.assertEqual(data['triggered_count'], 0)
        self.assertEqual(data['witness_reviewed_chars'], 3000)
        self.assertGreater(data['witness_source_chars'], 3000)
        self.assertIsNone(data['verdict'])

    def test_synthesis_bad_reply_has_no_verdict_or_score_shift(self):
        for malformed in ('not JSON', '[]', '{}'):
            with self.subTest(malformed=malformed):
                data = self.synth_case(malformed)
                self.assertEqual(data['witness_status'], 'format_error')
                self.assertIsNone(data['verdict'])
                self.assertIsNone(data['witness_observation'])
                self.assertEqual(data['detector_status'], 'no_triggers')
                self.assertEqual(data['entropy_synthesized'], 12)


if __name__ == '__main__':
    unittest.main()
