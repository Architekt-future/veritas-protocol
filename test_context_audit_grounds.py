"""Audit recommendations, explicit distinctions, and local toy-model assumptions."""
import unittest
from veritas_completeness_checker import ContextCompletenessChecker


class AuditGroundsTests(unittest.TestCase):
    def setUp(self):
        self.c = ContextCompletenessChecker()

    def candidates(self, text):
        return [v[2] for v in self.c._claim_candidates(text)]

    def test_audit_ground_quantifier_only(self):
        for text in (
            'Зате маємо всі підстави вимагати перевірки запропонованого правила і того, хто матиме право його застосовувати.',
            'Ми маємо всі підстави просити аудиту нової метрики.',
            'We have all grounds to request an audit of this procedure.',
            'However, we have all reasons to demand a review of the proposed rule.',
        ):
            with self.subTest(text=text):
                self.assertEqual(self.candidates(text), [])

    def test_preserve_other_cues_and_factual_claims(self):
        for text in (
            'Ми маємо всі підстави стверджувати, що правила порушено.',
            'Маємо всі підстави вимагати перевірки правила, але оператор завжди приховує докази.',
            'Маємо всі підстави вимагати перевірки процедури і всі посадовці приховують документи.',
            'We have all reasons to believe the company concealed documents.',
            'We have all grounds to request an audit of the decision, but the operator always hides evidence.',
            'We have all grounds to request an audit of the decision and the company always hides evidence.',
        ):
            with self.subTest(text=text):
                self.assertTrue(self.candidates(text))

    def test_explicit_non_lockstep_distinction(self):
        for text in (
            "Право на аудит і право на виконання — різні питання. Вони не з'являються всі разом і не мають зникати всі разом.",
            'Permissions and duties are distinct dimensions. They do not appear all together and need not disappear all together.',
        ):
            with self.subTest(text=text):
                self.assertEqual(self.candidates(text), [])
        for text in (
            "Вони не з'являються всі разом і не мають зникати всі разом.",
            "Право на аудит і право на виконання — різні питання. Вони не з'являються всі разом і не мають зникати всі разом, але уряд завжди приховує докази.",
            'They do not appear all together and need not disappear all together.',
            'Permissions and duties are distinct dimensions. They all always conceal evidence.',
        ):
            with self.subTest(text=text):
                self.assertTrue(self.candidates(text))

    def test_subjunctive_model_requires_adjacent_reality_contrast(self):
        texts=(
            'Ідеальний контролер був би дуже зручним для моделювання. Він завжди правильно вирішує, кому слід дозволити діяти. На жаль, у реальності все інакше.',
            'An ideal controller would be convenient for modeling. It always correctly decides what to do. In reality, knowledge is incomplete.',
        )
        for text in texts:
            with self.subTest(text=text):
                self.assertEqual(self.candidates(text), [])
        for text in (
            'Офіційний контролер зручний для моделювання. Він завжди правильно вирішує, кому слід дозволити діяти. На жаль, у реальності все інакше.',
            'Ідеальний контролер був би зручним для моделювання. Він завжди правильно вирішує, кому слід дозволити діяти.',
            'Ідеальний контролер був би зручним для моделювання. Він завжди приховує докази. У реальності існують помилки.',
            'A controller would be convenient for modeling. It always hides evidence. In reality there are errors.',
            'A controller would be convenient for modeling. It always correctly decides what to do, but governments always hide evidence. In reality there are errors.',
        ):
            with self.subTest(text=text):
                self.assertTrue(self.candidates(text))

    def test_labelled_reference_is_lookup_signal_not_counterposition(self):
        prefix=('Уряд завжди приховує докази. У повідомленні описано загальні процедури громади, різні матеріали, '
                'публічні витрати і подальші адміністративні рішення, які можуть бути предметом порівняння під час наступного детального дослідження та незалежного аудиту.')
        def dims(t): return {x['dimension_en'] for x in self.c.analyze(t)['missing_dimensions']}
        for url in ('За [оригінальним звітом](https://example.org/report), ', 'According to [the original report](https://example.org/report), '):
            self.assertNotIn('SOURCE', dims(url + prefix))
            self.assertIn('ALTERNATIVE POSITION', dims(url + prefix))
        for token in ('Джерело не наведено.', '[](#source)', '![figure](https://example.org/image)', 'https://example.org/critics/always', '[Прогноз погоди](https://example.org/weather)', 'Компанія опублікувала [прогноз погоди](https://example.org/weather).'):
            self.assertIn('SOURCE', dims(prefix+' '+token))
            self.assertIn('ALTERNATIVE POSITION', dims(prefix+' '+token))


if __name__ == '__main__':
    unittest.main()
