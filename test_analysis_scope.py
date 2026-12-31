"""Offline regression for core analysis cap and coverage telemetry."""
import os
import unittest
from pathlib import Path
from unittest.mock import patch

class AnalysisScopeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with patch('threading.Thread.start'), patch.dict(os.environ, {}, clear=True):
            import app
        cls.a = app

    def test_exact_limits(self):
        for n in (2499, 2500, 2501, 2999, 3000, 3001, 4000, 5999, 6000, 6001, 6500):
            with self.subTest(n=n):
                text = ' '.join(map(str, range(n)))
                bounded, scope = self.a._bound_analysis_text(text)
                self.assertEqual(len(bounded.split()), min(n, 6000))
                self.assertEqual(scope, dict(input_words=n, analyzed_words=min(n, 6000),
                    limit_words=6000, truncated=n>6000))
                self.assertTrue(text.startswith(bounded))
                if n <= 6000:
                    self.assertEqual(text,bounded)

    def test_linebreaks_and_whitespace(self):
        text = '  ' + ('word\u00a0' * 3000) + '\n\n' + ('слово\t' * 3000) + 'TAIL'
        bounded, scope = self.a._bound_analysis_text(text)
        self.assertTrue(scope['truncated'])
        self.assertIn('\n\n', bounded)
        self.assertNotIn('TAIL', bounded)
        self.assertEqual(len(bounded.split()), 6000)

    def test_late_claim_is_included_only_within_new_cap(self):
        from veritas_completeness_checker import ContextCompletenessChecker
        checker = ContextCompletenessChecker()
        neutral = 'Звіт зафіксував дані. '
        claim = 'Уряд завжди приховує докази.'
        inside = neutral * 1001 + claim
        outside = neutral * 2000 + claim
        inside_text, inside_scope = self.a._bound_analysis_text(inside)
        outside_text, outside_scope = self.a._bound_analysis_text(outside)
        self.assertGreater(len(inside.split()), 3000)
        self.assertFalse(inside_scope['truncated'])
        self.assertEqual(inside_text, inside)
        self.assertTrue(checker._claim_without_counterposition(inside_text))
        self.assertTrue(outside_scope['truncated'])
        self.assertEqual(outside_scope['analyzed_words'], 6000)
        self.assertNotIn(claim, outside_text)
        self.assertIsNone(checker._claim_without_counterposition(outside_text))

    def test_actual_route_current_article(self):
        p = os.environ.get('ANALYSIS_TEST_ARTICLE')
        if not p:
            self.skipTest('article fixture not supplied')
        text = Path(p).read_text()
        self.assertGreater(len(text.split()), 2500)
        self.assertLessEqual(len(text.split()), 6000)
        # Disable external context, model and database in this offline route test.
        with patch.object(self.a.engine, 'context_engine', None), \
             patch.object(self.a, 'log_analysis'), \
             patch.dict(os.environ, {}, clear=True):
            client = self.a.app.test_client()
            response = client.post('/api/analyze', json={'text': text})
            long_text = text + '\n\n' + ' '.join(['Контроль'] * (6001-len(text.split())))
            long_response = client.post('/api/analyze', json={'text': long_text})
        self.assertEqual(response.status_code, 200, response.get_json())
        data = response.get_json()
        self.assertEqual(data['analysis_scope']['analyzed_words'], len(text.split()))
        self.assertFalse(data['analysis_scope']['truncated'])
        self.assertEqual(data['diagnostics']['word_count'], len(text.split()))
        self.assertEqual(data['article_text'], text)
        self.assertEqual(long_response.status_code, 200, long_response.get_json())
        long_data = long_response.get_json()
        self.assertEqual(long_data['analysis_scope'], dict(input_words=6001, analyzed_words=6000, limit_words=6000, truncated=True))
        self.assertEqual(long_data['diagnostics']['word_count'], 6000)
        self.assertEqual(long_data['article_text'], long_text)
