import unittest

from veritas_completeness_checker import ContextCompletenessChecker


class RecognitionAndMethodScopeTests(unittest.TestCase):
    def setUp(self):
        self.checker = ContextCompletenessChecker()

    def alternative(self, text):
        result = self.checker.analyze(text + '\nЗа даними звіту, описано роботу установ, витрати і масштаби діяльності, бо потрібно оцінити доступність допомоги.')
        return next((d['claim_excerpt'] for d in result['missing_dimensions']
                     if d['dimension_en'] == 'ALTERNATIVE POSITION'), None)

    def test_dated_recognition_heading_with_matching_local_report(self):
        for heading, report in (
            ('2017 рік: загроза вже відома', 'У лютому 2017 року Кіберполіція публічно повідомляла про небезпечні спільноти.'),
            ('2021 рік: загроза зафіксована', 'У 2021 році правоохоронці повідомили про небезпечний вплив.'),
        ):
            with self.subTest(heading=heading):
                self.assertIsNone(self.alternative(heading + '\n' + report))

    def test_date_does_not_exempt_threat_callback_or_unrelated_source(self):
        heading = '2017 рік: загроза вже відома'
        for report in (
            'У лютому 2018 року Кіберполіція повідомляла про небезпечні спільноти.',
            'У лютому 2017 року Кіберполіція не повідомляла про небезпечні спільноти.',
            'У лютому 2017 року Кіберполіція повідомляла про фінансування.',
            'У лютому 2017 року Кіберполіція нібито повідомляла про небезпечні спільноти.',
            '',
        ):
            with self.subTest(report=report):
                self.assertEqual(self.alternative(heading + '\n' + report), heading)

    def test_unqualified_heading_claim_remains_eligible(self):
        heading = '2017 рік: загроза була неминучою'
        self.assertEqual(self.alternative(
            heading + '\nУ лютому 2017 року Кіберполіція повідомляла про небезпечні спільноти.'), heading)

    def test_heading_does_not_hide_coordinated_categorical_claim(self):
        lead = ('2017 рік: загроза вже відома, але оператор завжди приховує докази.\n'
                'У лютому 2017 року Кіберполіція повідомляла про небезпечні спільноти.')
        claims = [clause for _, _, clause, _ in self.checker._claim_candidates(lead)]
        self.assertTrue(any('завжди' in c for c in claims))

    def test_bound_class_observation_has_explicit_contrast_and_evidence(self):
        evidence = 'Відомі документально зафіксовані підстави розглядати проблему як міжплатформну.'
        disclaimer = 'Це не доводить, що конкретні організатори 2017 року перемістилися до Telegram.'
        claim = 'Проте доводить, що загроза відповідного типу не обмежувалася початковим цифровим середовищем.'
        self.assertIsNone(self.alternative(' '.join((evidence, disclaimer, claim))))

    def test_class_observation_requires_both_adjacent_premises(self):
        evidence = 'Відомі документовані випадки на різних платформах.'
        disclaimer = 'Це не доводить, що конкретні організатори перейшли до нового сервісу.'
        claim = 'Проте доводить, що загроза відповідного типу не обмежувалася початковим середовищем.'
        for intro in (
            evidence,
            disclaimer,
            'Не існує документованих випадків на різних платформах. ' + disclaimer,
            evidence + ' Чекаємо на звіт. ' + disclaimer,
            evidence + ' Це доводить, що конкретні організатори перейшли до нового сервісу.',
        ):
            with self.subTest(intro=intro):
                self.assertEqual(self.alternative(intro + ' ' + claim), claim)

    def test_class_observation_does_not_hide_unbounded_allegation(self):
        lead = ('Відомі документовані випадки на різних платформах. '
                'Це не доводить, що конкретні організатори перейшли до нового сервісу. ')
        claim = 'Проте доводить, що загроза завжди приховувалася організаторами.'
        self.assertEqual(self.alternative(lead + claim), claim)

    def test_proof_requirement_is_normative_not_empirical(self):
        intro = ('Якщо втручання зменшує доступність, слід оцінити результат. '
                 'Якщо загроза змінює середовище, слід переглянути рішення. ')
        claim = 'Жоден із цих сценаріїв не повинен вважатися доведеним наперед.'
        self.assertIsNone(self.alternative(intro + claim))
        self.assertEqual(self.alternative(claim), claim)
        self.assertEqual(self.alternative('Якщо змінюються обставини, переглядаємо рішення. ' + claim), claim)
        factual = 'Жоден із цих сценаріїв не здійсниться.'
        self.assertEqual(self.alternative(intro + factual), factual)

    def test_proof_requirement_does_not_exempt_another_claim(self):
        intro = ('Якщо втручання зменшує доступність, слід оцінити результат. '
                 'Якщо загроза змінює середовище, слід переглянути рішення. ')
        claim = 'Жоден із цих сценаріїв не повинен вважатися доведеним наперед.'
        other = 'Уряд завжди приховує докази.'
        self.assertEqual(self.alternative(intro + claim + ' ' + other), other)
        self.assertTrue(any('завжди' in c for _, _, c, _ in self.checker._claim_candidates(
            intro + claim[:-1] + ', але уряд завжди приховує докази.')))

    def test_indicator_goal_distinction(self):
        first = 'Кількість звернень може бути важливим операційним показником.'
        second = 'Частка завершених заходів може характеризувати масштаб діяльності.'
        claim = 'Але жоден із цих показників не повинен отримувати статус кінцевої мети.'
        goal = 'Кінцевою метою є зменшення ризику для дітей.'
        self.assertIsNone(self.alternative(' '.join((first, second, claim, goal))))
        for context in (
            (first, claim, goal),
            (first, first, claim, goal),
            (first, second, claim),
        ):
            with self.subTest(context=context):
                self.assertEqual(self.alternative(' '.join(context)), claim)

    def test_indicator_goal_distinction_does_not_exempt_outcome_or_allegation(self):
        intro = ('Кількість звернень може бути важливим операційним показником. '
                 'Кількість проведених заходів може характеризувати масштаб діяльності. ')
        goal = ' Кінцевою метою є зменшення ризику.'
        claim = 'Жоден із цих показників не вимірює шкоду.'
        self.assertEqual(self.alternative(intro + claim + goal), claim)
        normative = 'Але жоден із цих показників не повинен отримувати статус кінцевої мети.'
        other = 'Уряд завжди приховує докази.'
        self.assertEqual(self.alternative(intro + normative + goal + ' ' + other), other)


if __name__ == '__main__':
    unittest.main()
