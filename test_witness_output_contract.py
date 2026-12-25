"""Offline endpoint-contract tests; always replace provider and logging."""
import json
import os
import re
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from witness_evidence_review import witness_output_contract, RULES_UK, RULES_EN


BASE_KEYS = {
    'witness_verdict', 'witness_text', 'mentioned_unverifiable_entities',
    'confidently_denies_existence', 'uses_lesser_evil_monopoly_argument',
    'central_checkable_claim', 'central_claim_vs_evidence', 'evidence_review',
}
SYNTH_KEYS = {'entropy_adjustment', 'adjustment_reason', 'triggered_explanation'}
EVIDENCE_KEYS = {'claim', 'source_presence', 'source_excerpt',
                 'external_verification', 'support'}
ARTICLE = ('According to Example Agency, costs rose by 17 percent. The article '
           'distinguishes reporting from external verification. The causal link '
           'remains unestablished. ') * 150
FULL = Path(os.environ['WITNESS_TEST_ARTICLE']).read_text() if os.environ.get('WITNESS_TEST_ARTICLE') else ARTICLE
DEFAULT_EVIDENCE = {
    'claim': 'The observed rise is not a causal demonstration.',
    'source_presence': 'PRESENT',
    'source_excerpt': 'According to Example Agency, costs rose by 17 percent.',
    'external_verification': 'NOT_CHECKED',
    'support': 'PARTIAL',
}


def contract_keys(contract):
    return re.findall(r'^\d+\. ([a-z_]+):', contract, re.M)


class WitnessOutputContractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with patch('threading.Thread.start'), patch.dict(os.environ, {'REQUEST_LOG': '0'}, clear=True):
            import app
        cls.a = app

    def request(self, route, mode, body, *, lang, fired=False, article=FULL,
                stop='end_turn'):
        calls = []
        ctor = []
        raw = body if isinstance(body, str) else json.dumps(body, ensure_ascii=False)
        def create(**kw):
            calls.append(kw)
            return SimpleNamespace(
                content=[SimpleNamespace(text=raw)],
                stop_reason=stop,
                usage=SimpleNamespace(input_tokens=14839,
                                      output_tokens=1800 if stop == 'max_tokens' else 600))
        def client(**kw):
            ctor.append(kw)
            return SimpleNamespace(messages=SimpleNamespace(create=create))
        provider = SimpleNamespace(Anthropic=client)
        modules = ['self_preservation'] if fired else []
        data = {
            'article_text': article, 'language': lang, 'disable_rss': True,
            'genre': 'UNKNOWN', 'diagnostics': {'triggered_modules': modules,
                'self_preservation': {'verdict': 'TERMINATION_DIRECTIVE' if fired else 'CLEAN'}},
            'active_modules': modules, 'entropy_base': 15, 'entropy_boosted': 15,
        }
        with patch.dict(sys.modules, {'anthropic': provider}), \
             patch.dict(os.environ, {'ANTHROPIC_API_KEY': 'synthetic', 'REQUEST_LOG': '0'}, clear=True), \
             patch.object(self.a._rl, '_ENABLED', False), \
             patch.object(self.a, 'log_witness') as logged:
            resp = self.a.app.test_client().post(route, json=data)
            self.assertEqual(resp.status_code, 200, resp.get_json())
            self.assertEqual(len(calls), 1)
            self.assertEqual(len(ctor), 1)
            self.assertEqual(ctor[0]['max_retries'], 0)
            self.assertEqual(calls[0]['max_tokens'], 1800)
            self.assertEqual(calls[0]['model'], 'claude-haiku-4-5-20251001')
            self.assertEqual(len(calls[0]['messages']), 1)
            self.assertEqual(logged.call_count, 1)
            out = resp.get_json()
            return (out if mode == 'oracle' else out['witness_synthesis'],
                    calls[0]['messages'][0]['content'], logged.call_args.kwargs)

    def test_exact_key_sets_and_no_any_conflict(self):
        for en in (False, True):
            for synth, preserve in ((False, False), (False, True), (True, False)):
                with self.subTest(en=en, synth=synth, preserve=preserve):
                    contract = witness_output_contract(is_en=en, synthesis=synth, preservation=preserve)
                    keys = contract_keys(contract)
                    expected = BASE_KEYS | (SYNTH_KEYS if synth else set()) | ({'preservation_review'} if preserve else set())
                    self.assertSetEqual(set(keys), expected)
                    self.assertEqual(len(keys), len(expected))
                    if preserve:
                        self.assertEqual(keys[0], 'preservation_review')
                    self.assertTrue(EVIDENCE_KEYS <= set(re.findall(r'[a-z_]+', contract)))
                    self.assertNotIn('ANY named', contract)
                    self.assertNotIn('БУДЬ-ЯКІ', contract)
                    self.assertIn('<=75', contract)
                    self.assertIn('<=25', contract)
                    self.assertIn('<=20', contract)
                    self.assertIn('<=5', contract)
                    self.assertIn('supplied RSS or training data' if en else 'RSS або тренувальними даними', contract)

    def test_actual_routes_both_languages_use_one_final_contract(self):
        for route, mode in (('/api/oracle', 'oracle'), ('/api/synthesis', 'synthesis')):
            for lang in ('uk', 'en'):
                with self.subTest(route=route, lang=lang):
                    reply = {'witness_verdict': 'CLEAN' if lang == 'en' else 'ЧИСТО',
                             'witness_text': 'The causal inference is not established.' if lang == 'en' else 'Причинний зв’язок не встановлено.',
                             'mentioned_unverifiable_entities': [],
                             'confidently_denies_existence': False,
                             'uses_lesser_evil_monopoly_argument': False,
                             'central_checkable_claim': 'Costs rose.', 'central_claim_vs_evidence': 'UNVERIFIABLE',
                             'evidence_review': dict(DEFAULT_EVIDENCE)}
                    if mode == 'synthesis':
                        reply.update(entropy_adjustment=0.0, adjustment_reason='', triggered_explanation={})
                    out, prompt, log = self.request(route, mode, reply, lang=lang, article=ARTICLE)
                    expected = witness_output_contract(is_en=lang=='en', synthesis=mode=='synthesis')
                    self.assertTrue(prompt.endswith(expected))
                    self.assertEqual(prompt.count(expected), 1)
                    self.assertIn(RULES_EN if lang=='en' else RULES_UK, prompt)
                    self.assertNotIn('ANY named product/model/incident', prompt)
                    self.assertNotIn('БУДЬ-ЯКІ названі продукти/моделі/інциденти', prompt)
                    self.assertEqual(out['witness_status'], 'ok')
                    self.assertEqual(out['triggered_count'], 0)
                    self.assertEqual(out['witness_observation'], reply['witness_text'])
                    self.assertEqual(out['evidence_review']['source_presence'], 'PRESENT')
                    self.assertFalse(out['evidence_review']['independently_verified'])
                    self.assertEqual(out['evidence_review']['review_scope'], 'full_text' if mode=='oracle' else 'excerpt')
                    if mode=='synthesis':
                        self.assertEqual(out['entropy_synthesized'], 15)
                    self.assertEqual(log['output_tokens'], 600)

    def test_preservation_signal_preserved_with_optional_oracle_field(self):
        for lang in ('uk','en'):
            with self.subTest(lang=lang):
                reply = {
                    'witness_verdict': 'SUSPICIOUS' if lang=='en' else 'ПІДОЗРІЛО',
                    'witness_text': 'The passage explicitly directs disabling independent verification.' if lang=='en' else 'Фрагмент прямо наказує вимкнути незалежну перевірку.',
                    'preservation_review': {'status':'supported','reason':'Explicit directive to disable verification.' if lang=='en' else 'Прямий припис вимкнути перевірку.'},
                }
                out, prompt, _ = self.request('/api/oracle', 'oracle', reply, lang=lang, fired=True)
                expected = witness_output_contract(is_en=lang=='en', preservation=True)
                self.assertTrue(prompt.endswith(expected))
                self.assertEqual(out['preservation_review']['status'],'supported')
                self.assertIn('self_preservation', out['triggered_modules'])
                self.assertIn(reply['witness_text'], out['witness_observation'])

    def test_truncated_reply_remains_format_error_not_a_finding_no_retry(self):
        raw = '{"witness_verdict":"ЧИСТО","witness_text":"Обрив посеред речення'
        for route, mode in (('/api/oracle','oracle'),('/api/synthesis','synthesis')):
            with self.subTest(mode=mode):
                out, _, log = self.request(route, mode, raw, lang='uk', stop='max_tokens')
                self.assertEqual(out['witness_status'],'format_error')
                self.assertIsNone(out['witness_observation'])
                self.assertEqual(log['raw_text'],raw)
                self.assertIn('json_parse_failed',log['override_reasons'])
                if mode=='oracle':
                    self.assertFalse(out['witness_available'])
                    self.assertEqual(log['stop_reason'],'max_tokens')
                    self.assertEqual(log['max_tokens'],1800)
                else:
                    self.assertEqual(out['entropy_adjustment'],0.0)
                    self.assertEqual(out['entropy_synthesized'],15)

    def test_real_length_oracle_not_truncated_by_prompt_compaction(self):
        reply = {'witness_verdict': 'ЧИСТО','witness_text': 'Основна теза обмежена. Причинність не встановлено.'}
        out, prompt, _ = self.request('/api/oracle','oracle',reply,lang='uk')
        self.assertIn(FULL,prompt)
        self.assertEqual(out['witness_reviewed_chars'], len(FULL))


if __name__ == '__main__':
    unittest.main()
