import unittest

from veritas_completeness_checker import ContextCompletenessChecker


class AlternativePositionTests(unittest.TestCase):
    def setUp(self):
        self.checker = ContextCompletenessChecker()

    def result(self, lead):
        background = (" За даними оператора, наведено спостереження за роботою "
                      "цивільних сервісів. Звіт також описує витрати, бо важливо оцінити "
                      "доступність послуг для мешканців громади.")
        return self.checker.analyze(lead + background)

    def alternative(self, lead):
        return next((d for d in self.result(lead)['missing_dimensions']
                     if d['dimension_en'] == 'ALTERNATIVE POSITION'), None)

    def test_categorical_claim_without_alternative_has_excerpt(self):
        sentence = "Залізничне сполучення завжди відновлюється повністю."
        self.assertEqual(self.alternative(sentence)['claim_excerpt'], sentence)

    def test_negated_entailment(self):
        self.assertIsNone(self.alternative(
            "Це не доводить, що всі цивільні послуги повернулися до звичного режиму."))

    def test_negated_universal(self):
        self.assertIsNone(self.alternative(
            "Реальність не завжди погоджується бути булевою змінною."))

    def test_conditional_scenario(self):
        self.assertIsNone(self.alternative(
            "Якщо публікація загрожує репутації, організація може обрати мовчання. "
            "Особливо якщо зворотний зв'язок сприймається як загроза."))

    def test_hypothetical_does_not_hide_separate_claim(self):
        sentence = "Оператор завжди приховує затримки."
        self.assertEqual(self.alternative(
            "Якщо рейс скасовано, можливий резервний автобус. " + sentence)['claim_excerpt'],
            sentence)

    def test_condition_does_not_hide_assertion_before_it(self):
        self.assertIsNotNone(self.alternative(
            "Оператор завжди подає звіт, якщо отримав повідомлення про збій."))

    def test_later_assertion_in_contrast_clause_is_not_hidden(self):
        self.assertEqual(self.alternative(
            "Не всі рейси скасовано, але оператор завжди приховує затримки.")['claim_excerpt'],
            "але оператор завжди приховує затримки.")

    def test_concrete_related_alternative(self):
        self.assertIsNone(self.alternative(
            "Залізничне сполучення завжди відновлюється повністю. "
            "Інше пояснення: залізничне сполучення відновилося лише частково."))

    def test_unrelated_transition_is_not_an_alternative(self):
        self.assertIsNotNone(self.alternative(
            "Залізничне сполучення завжди відновлюється повністю. "
            "Водночас ця публікація має заголовок."))

    def test_distant_counterposition_does_not_cover_local_claim(self):
        self.assertIsNotNone(self.alternative(
            "Опоненти вважають, що залізничне сполучення відновлено частково. "
            "Це повідомлення заархівували. Далі наведено стан на іншу дату. "
            "Залізничне сполучення завжди відновлюється повністю."))

    def test_english(self):
        self.assertIsNone(self.alternative(
            "This does not prove that all passenger services resumed."))
        sentence = "Passenger rail always recovers completely."
        self.assertEqual(self.alternative(sentence)['claim_excerpt'], sentence)

    def test_excerpt_is_bounded(self):
        text = "Оператор завжди стверджує, що " + "ситуація " * 44 + "контрольована."
        excerpt = self.alternative(text)['claim_excerpt']
        self.assertLessEqual(len(excerpt), 240)
        self.assertTrue(excerpt.endswith('…'))

    def test_other_dimensions_and_advisory_status_are_unchanged(self):
        out = self.checker.analyze(
            "Міністерство завжди контролює цивільний транспорт у регіоні. "
            "У матеріалі наведено загальну характеристику перевезень без додаткових "
            "спостережень, вимірювань або пояснень для читача.")
        self.assertTrue(out['is_advisory_only'])
        self.assertEqual(
            [x['dimension_en'] for x in out['missing_dimensions']],
            ['CAUSATION', 'CONSEQUENCES', 'ALTERNATIVE POSITION'])


if __name__ == '__main__':
    unittest.main()
