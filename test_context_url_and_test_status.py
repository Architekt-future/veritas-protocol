"""URL metadata and bounded protocol statuses are not universal allegations."""
import unittest
from veritas_completeness_checker import ContextCompletenessChecker

class ContextUrlAndStatusTests(unittest.TestCase):
    def setUp(self):
        self.c = ContextCompletenessChecker()

    def candidates(self, text):
        return [v[2] for v in self.c._claim_candidates(text)]

    def alternative(self, text):
        text += (' За даними звіту, описано роботу установ, витрати та масштаби діяльності, '
                 'бо важливо оцінити роботу і результат для громадян.')
        return next((d['claim_excerpt'] for d in self.c.analyze(text)['missing_dimensions']
                     if d['dimension_en'] == 'ALTERNATIVE POSITION'), None)

    def test_url_destination_not_semantic_assertion(self):
        for text in (
            'За [каталогом](https://robocurve.org/all-runs/?leaderboard=bottle-flip) зафіксовано 18 880 положень.',
            'Catalogue: https://example.org/never-all-attack.',
            'Перелік записів (https://example.org/загроза/всі-ніколи).',
            'За [звітом](https://example.org/reports/(attack)/all?x=always) наведено 17 вимірів.',
            'Record: https://example.org/S0079(attack)60053-5.',
        ):
            with self.subTest(text=text):
                self.assertEqual(self.candidates(text), [])
                self.assertIsNone(self.alternative(text))

    def test_visible_label_and_independent_claim_still_flag(self):
        for text in (
            '[Уряд завжди приховує докази](https://example.org/all-runs).',
            '[Каталог](https://example.org/all-runs),всі політики обманюють.',
            'За [каталогом](https://example.org/all-runs) зафіксовано 5 спостережень, але оператор завжди приховує дані.',
            'The operator always hides evidence: https://example.org/all-runs.',
            'Офіційна загроза: https://example.org/attack.',
        ):
            with self.subTest(text=text):
                self.assertTrue(self.candidates(text))
                self.assertIsNotNone(self.alternative(text))

    def test_url_cannot_satisfy_alternative_view(self):
        claim = 'Уряд завжди приховує докази.'
        contrast_url = 'Див. https://example.org/critics/уряд-завжди-приховує-докази.'
        self.assertEqual(self.alternative(claim + ' ' + contrast_url), claim)
        self.assertIsNone(self.alternative(claim + ' Критики заперечують, що уряд приховує докази.'))
        self.assertIsNone(self.alternative(claim + ' [Критики заперечують](https://example.org/all), що уряд приховує докази.'))

    def test_explicit_finite_protocol_status(self):
        for text in (
            'Усі шість негативних випадків не дають балу, а всі три передбачені невизначеності зберігаються як UNKNOWN.',
            'Всі 4 контрольні тести отримали статус PASS.',
            'Всі етапи мають зафіксований STOP.',
            'All three predefined unknowns remain UNKNOWN.',
            'All 4 tests have status PASS.',
            'All phases have a recorded STOP.',
        ):
            with self.subTest(text=text):
                self.assertEqual(self.candidates(text), [])
                self.assertIsNone(self.alternative(text))

    def test_not_a_protocol_status_or_unbounded_claim(self):
        for text in (
            'Всі три політики обманюють.',
            'Всі три контрольні тести доводять безпеку системи.',
            'Всі прогони успішні.',
            'All three models always hide evidence.',
            'All tests prove the system safe.',
            'Всі етапи мають зафіксований STOP, але оператор завжди приховує докази.',
            'Всі три контрольні тести отримали статус PASS, а всі установи приховують документи.',
        ):
            with self.subTest(text=text):
                self.assertIsNotNone(self.alternative(text))

    def test_reported_source_not_removed(self):
        self.assertTrue(self.c._has_source_signal('За даними звіту [дані](https://example.org/all-runs).'))

if __name__ == '__main__':
    unittest.main()
