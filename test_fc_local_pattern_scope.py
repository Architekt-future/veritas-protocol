"""Finite reporting and local critical patterns, without venue or genre bypasses."""
import unittest
from veritas_calibrated_core import VeritasCalibratedCore
from veritas_completeness_checker import ContextCompletenessChecker

class CriticalPatternScopeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.e=VeritasCalibratedCore()
    def names(self, text):
        return {p['name'] for p in self.e._detect_patterns(text)}
    def test_punctuation_and_distance(self):
        for t in ('Контроль без правила дістав числовий результат. Далі аналізували феноменальну свідомість.',
                  'Контроль; інший приклад розглядає свідомість.',
                  'Контроль '+('документ ' * 14)+'свідомість.',
                  'Контроль\nСвідомість є окремим питанням.'):
            with self.subTest(t=t):
                self.assertNotIn('ДЗЕРКАЛЬНА_МАНІПУЛЯЦІЯ',self.names(t))
        for t in ('Контроль викривляє свідомість.',
                  'Зомбування руйнує критичне мислення.',
                  'Це брехня, а не правда.'):
            with self.subTest(t=t):
                self.assertIn('ДЗЕРКАЛЬНА_МАНІПУЛЯЦІЯ',self.names(t))
    def test_urls_and_token_boundaries(self):
        for t in ('[Ned Block](https://www.cambridge.org/core/journals/behavioral-and-brain-sciences/article/abs/on-a-confusion-about-a-function-of-consciousness) відокремив феноменальну свідомість.',
                  'Brain science описує свідомість.',
                  'AI розв’язує задачу. Свідомість ще не виміряно.',
                  'Декодер містить слово awakening.'):
            with self.subTest(t=t):
                self.assertNotIn('ЦИФРОВИЙ_МІСТИЦІЗМ',self.names(t))
        for t in ('AI — це цифрова душа.', 'NFT — це душа у цифровій формі.',
                  'Алгоритм дарує просвітлення.',
                  '[AI](https://example.test/brain-science) пробуджує свідомість.'):
            with self.subTest(t=t):
                self.assertIn('ЦИФРОВИЙ_МІСТИЦІЗМ',self.names(t))
    def test_real_claim_after_url_or_other_neutral_clause(self):
        t='[Контроль](https://example.test/brain-science) завершено. AI — це цифрова душа. Контроль руйнує критичне мислення.'
        self.assertTrue({'ДЗЕРКАЛЬНА_МАНІПУЛЯЦІЯ','ЦИФРОВИЙ_МІСТИЦІЗМ'} <= self.names(t))

class FiniteReportTests(unittest.TestCase):
    def setUp(self): self.c=ContextCompletenessChecker()
    def candidates(self,t): return [v[2] for v in self.c._claim_candidates(t)]
    def test_bounded_outcomes(self):
        for t in ('Вони не роблять його сліпим: рецензентка могла вгадувати умови зі змісту, а на F і G вгадала всі три.',
                  'The evaluator guessed all three conditions.',
                  'На жаль, **всі три** рекомендували у майбутньому перевірити критерій стабілізації.',
                  'All three agents recommended reviewing the scoring criterion.',
                  'Порівнювали два механізми: reject-all, allow-all.'):
            with self.subTest(t=t):self.assertEqual(self.candidates(t),[])
    def test_no_waiver_of_real_universal_claims(self):
        for t in ('Вона вгадала всі рішення уряду.',
                  'Всі три уряди приховують докази.',
                  'Всі завжди вгадують.',
                  'All governments conceal evidence.',
                  'Рецензентка вгадала всі три, але уряд завжди приховує докази.',
                  'Всі три рекомендували перевірити критерій успіху, але всі політики обманюють.',
                  'Порівнювали reject-all. Уряд завжди приховує докази.',
                  'The evaluator guessed all three conditions. All officials are corrupt.'):
            with self.subTest(t=t):self.assertTrue(self.candidates(t))
if __name__=='__main__':unittest.main()
