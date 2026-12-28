"""Scope of event labels in bounded methodological control-search chronology."""
import unittest
from veritas_completeness_checker import ContextCompletenessChecker


class ControlChronologyTests(unittest.TestCase):
    INTRO = ('І нарешті, є гучні зовнішньополітичні рішення, для яких у нашому '
             'неповному переліку не знайдено близького за часом релізу файлів: ')
    EVENTS = ('тарифний указ 2 квітня 2025 року і гренландський тарифний '
              'ультиматум січня 2026 року, від якого Трамп згодом відступив.')
    QUALIFIER = 'Це кандидати для повного контрольного пошуку, а не встановлена відсутність релізів.'
    BACKGROUND = (' За даними звіту, описано роботу установ, витрати та масштаби діяльності, '
                  'бо важливо оцінити роботу і результат для громадян.')

    def setUp(self):
        self.checker = ContextCompletenessChecker()

    def candidates(self, text):
        return [v[2] for v in self.checker._claim_candidates(text)]

    def alternative(self, text):
        result = self.checker.analyze(text + self.BACKGROUND)
        return next((d['claim_excerpt'] for d in result['missing_dimensions']
                     if d['dimension_en'] == 'ALTERNATIVE POSITION'), None)

    def test_exact_control_pair(self):
        text = self.INTRO + self.EVENTS + ' ' + self.QUALIFIER
        self.assertEqual(self.candidates(text), [])
        result = self.checker.analyze(text + self.BACKGROUND)
        self.assertEqual(result['completeness_score'], 0)
        self.assertEqual(result['missing_dimensions'], [])

    def test_paraphrased_bounded_chronology(self):
        text = ('Є події, для яких у попередньому реєстрі не виявлено близької за часом '
                'публікації документів: тарифний ультиматум 14 червня 2026 року. '
                'Це лише кандидати для контрольного пошуку, а не доведена відсутність публікацій документів.')
        self.assertEqual(self.candidates(text), [])
        self.assertIsNone(self.alternative(text))

    def test_absence_qualification_is_local_and_immediate(self):
        for suffix in ('', 'Ці рішення добре відомі.',
                       'Це підтверджена відсутність релізів.',
                       'Це кандидати для повного контрольного пошуку, а не встановлена відсутність публікацій.',
                       'Це кандидати для повного контрольного пошуку, а не встановлена відсутність релізів документів.',
                       'Окремо описано зміст подій. ' + self.QUALIFIER):
            with self.subTest(suffix=suffix):
                self.assertTrue(self.candidates(self.INTRO + self.EVENTS + ' ' + suffix))

    def test_incomplete_search_scope_not_generic_negation(self):
        for intro in (self.INTRO.replace('неповному', 'повному'),
                      self.INTRO.replace('не знайдено', 'знайдено'),
                      self.INTRO.replace('близького за часом ', ''),
                      'І нарешті, є зовнішньополітичні рішення: '):
            with self.subTest(intro=intro):
                self.assertTrue(self.candidates(intro + self.EVENTS + ' ' + self.QUALIFIER))

    def test_predicates_and_undated_items_are_not_qualified(self):
        for events in (
                'тарифний ультиматум.',
                'уряд висуває тарифний ультиматум січня 2026 року.',
                'гренландський тарифний ультиматум січня 2026 року доводить підступність уряду.',
                'тарифний указ і гренландський тарифний ультиматум січня 2026 року.'):
            with self.subTest(events=events):
                self.assertTrue(self.candidates(self.INTRO + events + ' ' + self.QUALIFIER))

    def test_category_label_does_not_exempt_coordinated_other_claims(self):
        other = 'всі політики обманюють.'
        for join in (', але ', '; ', ', і '):
            with self.subTest(join=join):
                text = self.INTRO + self.EVENTS[:-1] + join + other + ' ' + self.QUALIFIER
                self.assertTrue(any(other in c for c in self.candidates(text)))
        text = self.INTRO + self.EVENTS + ' ' + self.QUALIFIER + ' ' + other
        self.assertEqual(self.candidates(text), [other])
        self.assertEqual(self.alternative(text), other)
        other = 'Загроза була неминучою.'
        text = self.INTRO + self.EVENTS + ' ' + self.QUALIFIER + ' ' + other
        self.assertEqual(self.candidates(text), [other])

    def test_genuine_unqualified_claim_still_gets_advisory(self):
        claim = 'Уряд висунув тарифний ультиматум.'
        self.assertEqual(self.alternative(claim + ' ' + self.QUALIFIER), claim)
        claim = 'Всі документи приховали зумисно.'
        self.assertEqual(self.alternative(claim + ' ' + self.QUALIFIER), claim)


if __name__ == '__main__':
    unittest.main()
