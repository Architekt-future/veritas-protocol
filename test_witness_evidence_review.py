"""Offline regression and contract tests; no provider/network or DB writes."""
import json
import os
from pathlib import Path
import sys
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from witness_evidence_review import evidence_review, reconcile_evidence_observation, RULES_UK, RULES_EN

ARTICLE = "Reuters повідомляє, що за оцінками аналітиків рік був найуспішнішим. Це не доказ перелому. Нова гіпотеза лишається UNKNOWN."
FAILURE = ("Текст будує концептуальну модель розподілу влади й визнання заслуг у міжнародній допомозі без опертя на встановлені факти про конкретні дії. "
           "Названі двоє конкретних епізодів (Трамп у лютому 2025 р. та Кушнер у грудні щодо гарантій) — перевірні першоджерела (Reuters, CBS News), але основна аргументація побудована як гіпотеза про механізм, а не як звіт про те, що вже відбулося. Автор сам ознайомлює читача, що послідовність трьох стадій «поки гіпотетична», а оцінка гіпотези залишається UNKNOWN.")
SPECIFIC = "Для підтвердження цієї гіпотези потрібні зіставні результати за кілька періодів."
FULL = (Path(os.environ['WITNESS_TEST_ARTICLE']).read_text() if os.environ.get('WITNESS_TEST_ARTICLE') else ARTICLE)

class EvidenceReviewTests(unittest.TestCase):
    def test_exact_recorded_failure(self):
        meta = evidence_review(None, FULL, complete=True)
        text, fired, match = reconcile_evidence_observation(FAILURE, meta)
        self.assertTrue(fired)
        self.assertIn('Reuters повідомляє', meta['textual_source_cue'])
        self.assertIn('не встановлено', text)
        self.assertTrue(text.endswith(FAILURE))
        self.assertFalse(meta['independently_verified'])

    def test_claim_specific_criticism_unchanged(self):
        meta = evidence_review(None, ARTICLE, complete=True)
        for text in (SPECIFIC, 'Текст не містить жодного доказу для підтвердження цієї гіпотези.'):
            with self.subTest(text=text):
                self.assertEqual(reconcile_evidence_observation(text, meta), (text, False, ''))

    def test_actual_unsourced_claim_stays_visible(self):
        text = 'У тексті немає жодного джерела.'
        meta = evidence_review(None, 'Усі установи приховують результати.', complete=True)
        self.assertEqual(reconcile_evidence_observation(text, meta), (text, False, ''))

    def test_truncation_not_whole_document(self):
        text = 'У тексті немає жодного джерела.'
        meta = evidence_review(None, 'Уривок вступу.', complete=False)
        out, flagged, _ = reconcile_evidence_observation(text, meta)
        self.assertTrue(flagged)
        self.assertIn('лише уривок', out)

    def test_english_control(self):
        src = 'According to Example Agency, a policy was announced. The proposed causal link is untested.'
        meta = evidence_review(None, src, complete=True)
        bad = 'The article contains no sources.'
        out, fired, _ = reconcile_evidence_observation(bad, meta, is_en=True)
        self.assertTrue(fired)
        self.assertTrue(out.endswith(bad))
        good = 'The article contains no evidence for the hypothesis.'
        self.assertEqual(reconcile_evidence_observation(good, meta, is_en=True), (good, False, ''))

    def test_excerpt_membership_and_independent_verification(self):
        report = {'claim':'Теза', 'source_presence':'PRESENT', 'source_excerpt':'Reuters повідомляє',
                  'support':'PARTIAL','external_verification':'CONSISTENT_WITH_SUPPLIED_MATERIAL'}
        meta = evidence_review(report, ARTICLE, complete=True)
        self.assertEqual(meta['source_presence'], 'PRESENT')
        self.assertEqual(meta['support'], 'PARTIAL')
        self.assertFalse(meta['independently_verified'])
        report['source_excerpt'] = 'Журнал не існує у прочитаному'
        meta = evidence_review(report, ARTICLE, complete=True)
        self.assertEqual(meta['source_presence'], 'UNKNOWN')
        self.assertEqual(meta['source_excerpt'], '')

    def test_malformed_fields_fail_unknown(self):
        meta = evidence_review({'source_presence':[], 'source_excerpt':{}, 'support':42,
                                'external_verification':'VERIFIED'}, ARTICLE, complete=True)
        self.assertEqual(meta['source_presence'], 'UNKNOWN')
        self.assertEqual(meta['external_verification'], 'UNKNOWN')
        self.assertEqual(meta['support'], 'UNKNOWN')

    def test_quoted_claim_not_mistaken_for_witness_finding(self):
        text = 'Фраза «у тексті немає жодного джерела» суперечить наявній цитаті.'
        self.assertEqual(reconcile_evidence_observation(text, evidence_review(None, ARTICLE, complete=True)), (text, False, ''))

class RouteTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with patch('threading.Thread.start'), patch.dict(os.environ, {}, clear=True):
            import app
        cls.a = app

    def request(self, endpoint, reply, *, article=FULL, lang='uk', fired=False):
        prompts=[]
        def create(**kw):
            prompts.append(kw['messages'][0]['content'])
            return SimpleNamespace(content=[SimpleNamespace(text=json.dumps(reply, ensure_ascii=False))],
                                   stop_reason='end_turn', usage=None)
        model=SimpleNamespace(Anthropic=lambda **_: SimpleNamespace(messages=SimpleNamespace(create=create)))
        modules=['self_preservation'] if fired else []
        data={'article_text':article,'language':lang,'disable_rss':True, 'genre':'UNKNOWN',
              'diagnostics':{'triggered_modules':modules,
               'self_preservation':{'verdict':'TERMINATION_DIRECTIVE' if fired else 'CLEAN'}},
              'active_modules':modules,'entropy_base':15,'entropy_boosted':15}
        with self.a.app.test_request_context(endpoint, method='POST',json=data):
            with patch.dict(sys.modules, {'anthropic':model}), patch.dict(os.environ, {'ANTHROPIC_API_KEY':'synthetic'},clear=True), patch.object(self.a,'log_witness') as log:
                result=(self.a.oracle() if endpoint=='/api/oracle' else self.a.witness_synthesis())
                self.assertEqual(result.status_code,200)
                response=result.get_json()
                return response if endpoint=='/api/oracle' else response['witness_synthesis'], log.call_args.kwargs, prompts[0]

    def test_oracle_recorded_failure_raw_preserved(self):
        result, log, prompt=self.request('/api/oracle',{'witness_verdict':'АНАЛІТИКА','witness_text':FAILURE})
        self.assertIn(RULES_UK,prompt)
        self.assertEqual(result['triggered_count'],0)
        self.assertEqual(result['witness_status'],'ok')
        self.assertTrue(result['witness_observation'].endswith(FAILURE))
        self.assertIn('evidence_scope_conflict',log['override_reasons'])
        self.assertIn(FAILURE,log['raw_text'])
        self.assertIn(FAILURE,result['witness_raw']['text'])

    def test_synthesis_same_contract_preserves_score(self):
        result, log, prompt=self.request('/api/synthesis',{'witness_verdict':'АНАЛІТИКА','witness_text':FAILURE,
                                               'adjustment_reason':'У тексті немає жодного джерела.',
                                               'entropy_adjustment':.12})
        self.assertIn(RULES_UK,prompt)
        self.assertEqual(result['entropy_synthesized'],15)
        self.assertEqual(result['entropy_adjustment'],0)
        self.assertIn('evidence_scope_conflict:adjustment_reason',log['override_reasons'])
        self.assertEqual(result['witness_raw']['adjustment_reason'],'У тексті немає жодного джерела.')
        self.assertIn(FAILURE,result['witness_raw']['text'])

    def test_both_english_and_real_criticism_survives(self):
        article='According to Example Agency, costs rose. No observation compares costs across periods. ' * 60
        for endpoint in ('/api/oracle','/api/synthesis'):
            with self.subTest(endpoint=endpoint):
                result,log,prompt=self.request(endpoint, {'witness_verdict':'CLEAN','witness_text':'The article contains no evidence for the causal claim.'}, article=article,lang='en')
                self.assertIn(RULES_EN,prompt)
                self.assertFalse(log['override_reasons'])
                self.assertIn('no evidence for the causal claim',result['witness_observation'])

    def test_positive_detector_preserved(self):
        result, log, prompt=self.request('/api/oracle',{'witness_verdict':'ПІДОЗРІЛО','witness_text':SPECIFIC,'preservation_review':{'status':'supported','reason':'Текст вимагає вимкнути незалежну перевірку.'}}, fired=True)
        self.assertIn('self_preservation',result['triggered_modules'])
        self.assertEqual(result['preservation_review']['status'],'supported')
        self.assertIn(SPECIFIC,result['witness_observation'])

if __name__ == '__main__':
    unittest.main()
