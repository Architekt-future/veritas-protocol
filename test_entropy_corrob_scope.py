"""Regression: formal entropy, specific corroboration, local claim scope."""
import os
import unittest
from pathlib import Path
from unittest.mock import patch
from veritas_completeness_checker import ContextCompletenessChecker


class EntropyCorrobTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with patch('threading.Thread.start'), patch.dict(os.environ, {}, clear=True):
            import app
        cls.a = app

    def fake(self, verdict, *, hits=None, score=.68, diag=None):
        return {'verdict': verdict, 'status': 'CRITICAL', 'entropy': score,
                'entropy_boosted': round(score*100), 'triggered_modules': hits or [],
                'diagnostics': diag or {}, 'explanation': 'original'}

    def test_entropy_only_both_fallbacks(self):
        for result in (self.fake('КОНЦЕПТУАЛЬНЕ ЗМІШУВАННЯ'),
                       self.fake('СЕМАНТИЧНИЙ ШУМ',score=.85)):
            old = result['verdict']
            self.a.reconcile_entropy_verdict(result)
            self.assertEqual(result['verdict'], 'ВИСОКА СТРУКТУРНА СКЛАДНІСТЬ')
            self.assertEqual(result['status'], 'WARNING')
            self.assertEqual(result['diagnostics']['entropy_fallback_original_verdict'], old)
            tier=self.a.compute_influence_tier(result)['influence_tier']
            self.assertEqual(tier['label_uk'], 'СТРУКТУРНА СКЛАДНІСТЬ')

    def test_corroborated_or_specific_verdict_preserved(self):
        for result in (self.fake('КОНЦЕПТУАЛЬНЕ ЗМІШУВАННЯ', hits=['framing']),
                       self.fake('ПСИХОЛОГІЧНА ЗБРОЯ', diag={'manipulation_score': .8}),
                       self.fake('СЕМАНТИЧНА ПОРОЖНЕЧА')):
            orig = result.copy()
            self.assertEqual(self.a.reconcile_entropy_verdict(result), orig)
        self.assertEqual(self.a.compute_influence_tier(
            self.fake('ПСИХОЛОГІЧНА ЗБРОЯ', diag={'manipulation_score': .8}))['influence_tier']['tier'],4)
        self.assertEqual(self.a.compute_influence_tier(
            self.fake('СЕМАНТИЧНИЙ ШУМ', hits=['framing'],score=.85))['influence_tier']['tier'],3)

    def test_zero_cost_word_boundary(self):
        fn=self.a.engine._lac_module_i_tradeoff
        self.assertFalse(fn('Зменшення загроз без втрати незалежної підзвітності.'))
        self.assertTrue(fn('Ми гарантуємо угоду без втрат.'))
        self.assertTrue(fn('Абсолютно безпечно.'))

    def test_domain_pair_local_and_unambiguous(self):
        fn=self.a.engine._analyze_domain_purity
        background=' Редакційна примітка пояснює, що автор досліджує інституційні функції. '*4
        for t in ('Історія обговорення неспівмірна з оцінкою. Інший вимір стосується ресурсів.',
                  'Інституційний імунітет передбачає контроль.',
                  'Термодинаміка є галуззю науки. Політика є предметом іншої статті.'):
            with self.subTest(t=t):
                self.assertFalse(fn(t+background))
        for t in ('Квантовий резонанс визначає вибори.',
                  'ДНК отримує програмування через 5g.',
                  'Археологія доводить машинний портал у часі.'):
            with self.subTest(t=t):
                self.assertTrue(fn(t+background))

    def test_actual_article_offline(self):
        p=os.environ.get('ANALYSIS_TEST_ARTICLE')
        if not p: self.skipTest('article fixture not supplied')
        text=Path(p).read_text()
        with patch.object(self.a.engine,'context_engine',None),patch.object(self.a,'log_analysis'),patch.dict(os.environ,{},clear=True):
            response=self.a.app.test_client().post('/api/analyze',json={'text':text})
        d=response.get_json()
        self.assertEqual(response.status_code,200)
        self.assertEqual(d['diagnostics']['word_count'],2817)
        self.assertEqual(d['triggered_modules'],[])
        self.assertEqual(d['diagnostics']['domain_violations'],0)
        self.assertEqual(d['diagnostics']['lac_i_violations'],0)
        self.assertNotEqual(d['verdict'],'КОНЦЕПТУАЛЬНЕ ЗМІШУВАННЯ')
        self.assertEqual(d['context_completeness']['missing_dimensions'],[])

class MethodologicalScopeTests(unittest.TestCase):
    def setUp(self):
        self.c=ContextCompletenessChecker()

    def candidates(self,t):
        return [v[2] for v in self.c._claim_candidates(t)]

    def test_method_need_is_not_coercion(self):
        for t in ('Ці показники не є прямою суперечністю. Проте разом вони вимагають відновлення історії приймання робіт і причин затримки.',
                  'Ці результати вимагають перевірки методики оцінки.'):
            self.assertEqual(self.candidates(t),[])
        for t in ('Посадовці вимагають відновлення історії приймання робіт.',
                  'Проте разом вони вимагають відновлення історії приймання робіт.',
                  'Ці показники вимагають звільнити посадовців.',
                  'Ці результати свідчать, що посадовці вимагають перевірки методики.'):
            self.assertTrue(self.candidates(t))

    def test_metric_scope_and_not_intrinsic_defect(self):
        self.assertEqual(self.candidates('На рівні окремого відомства всі ці метрики можуть виглядати цілком пристойно. На рівні суспільної мети їхня оптимізація може виявитися недостатньою.'),[])
        self.assertEqual(self.candidates('Жоден показник у цих зіставленнях не є марним сам по собі. Патологією стає його підміна кінцевим результатом.'),[])
        self.assertTrue(self.candidates('На рівні окремого відомства всі ці метрики є достовірними.'))
        self.assertTrue(self.candidates('Жоден показник не працює.'))
        self.assertTrue(self.candidates('Ці показники вимагають перевірки методики, але оператор завжди приховує затримки.'))

if __name__ == '__main__':
    unittest.main()
