"""Finite archive operations must not turn a cardinal set into a universal claim."""
import unittest
from veritas_completeness_checker import ContextCompletenessChecker


BACKGROUND = (
    ' За даними звіту, описано процедури нагляду, витрати та результати роботи установи, '
    'бо дослідження має оцінити доступність документів і наслідки рішень.'
)


class FiniteLinkTransferScopeTests(unittest.TestCase):
    def setUp(self):
        self.checker = ContextCompletenessChecker()

    def candidates(self, text):
        return [r[2] for r in self.checker._claim_candidates(text)]

    def dimensions(self, text):
        return [r['dimension_en'] for r in self.checker.analyze(text)['missing_dimensions']]

    def test_completed_transfer_of_numbered_links(self):
        for text in (
            'Перед публікацією продовження редакторка відкрила повну редакцію, '
            'перенесла текст і всі дев’ять посилань до спільної бібліотеки та звірила новизну.',
            "Редакторка перенесла текст й всі дев'ять посилань до бібліотеки.",
            'Редактор скопіював всі 12 посилань у репозиторій.',
            'Редактор переніс всі шість посилань до архіву.',
            'The editor copied the text and all nine links into the public archive.',
            'The reviewer transferred all 12 links to the repository.',
        ):
            with self.subTest(text=text):
                self.assertEqual(self.candidates(text), [])
                self.assertEqual(self.dimensions(text + BACKGROUND), [])

    def test_mixed_or_repeated_strong_cues_are_not_hidden(self):
        for text in (
            'Редактор переніс всі 9 посилань до архіву та завжди приховує докази.',
            'Редактор переніс всі 9 посилань до архіву, але оператор завжди приховує докази.',
            'Редактор переніс всі 9 посилань до архіву; оператор завжди приховує докази.',
            'Редактор переніс всі 9 посилань до архіву з усіх документів і ніколи не відкриває їх.',
            'The editor copied all nine links into the public archive and always hides evidence.',
            'The editor copied all nine links into the public archive from all accounts.',
        ):
            with self.subTest(text=text):
                self.assertTrue(self.candidates(text))
                self.assertIn('ALTERNATIVE POSITION', self.dimensions(text + BACKGROUND))

    def test_nonarchive_or_unbounded_claim_remains_eligible(self):
        for text in (
            'Редактор переніс всі посилання до архіву.',
            'Оператор заблокував всі дев’ять посилань до архіву.',
            'Всі дев’ять посилань підтверджують причетність установи до шахрайства.',
            'Редактор скопіював всі 12 посилань до чужого акаунта.',
            'Редактор переніс всі 0 посилань до архіву.',
            'Редактор переніс всі 12 звинувачення до архіву.',
            'The editor copied all links into the archive.',
            'The operator blocked all nine links into the archive.',
            'All nine links prove the operator acted illegally.',
        ):
            with self.subTest(text=text):
                self.assertTrue(self.candidates(text))
                self.assertIn('ALTERNATIVE POSITION', self.dimensions(text + BACKGROUND))

    def test_attribution_requirement_is_not_waived(self):
        text = ('Міністерство перенесло всі дев’ять посилань до архіву. '
                'У матеріалі описано процедури перевірки, практичне застосування, документи, '
                'технічну інфраструктуру, підготовку матеріалів для публікації, '
                'організацію бібліотеки та формальний процес відновлення '
                'локальних копій у цифровому середовищі окремої установи.')
        self.assertIn('SOURCE', self.dimensions(text))


class AuthorEqualityContrastTests(unittest.TestCase):
    def setUp(self):
        self.checker = ContextCompletenessChecker()
        self.setup = 'Зрештою, всі автори рівні.'
        self.rejoinder = ('А от ступінь незалежності їхньої бібліотеки — '
                          'це вже не декларація, а характеристика її архітектури.')

    def dimensions(self, text):
        return [r['dimension_en'] for r in self.checker.analyze(text + BACKGROUND)['missing_dimensions']]

    def test_explicit_operational_contrast(self):
        self.assertEqual(self.dimensions(self.setup + '\n\n' + self.rejoinder), [])
        self.assertEqual(self.dimensions('Всі автори рівні. А от рівень автономії їхнього архіву — '
                                         'це не декларація, а характеристика його архітектури.'), [])

    def test_generic_remote_or_unrelated_contrast_is_not_waived(self):
        for text in (
            self.setup,
            self.setup + ' Редактор продовжив опис. ' + self.rejoinder,
            'Зрештою, всі чиновники рівні. ' + self.rejoinder,
            self.setup + ' А от незалежність бібліотеки важлива.',
            self.setup + ' А от ступінь незалежності її бібліотеки — це вже характеристика архітектури.',
            self.setup + ' А от ступінь незалежності їхньої бібліотеки — це характеристика її архітектури.',
            self.setup + ' ' + self.rejoinder + ' Оператор завжди приховує докази.',
        ):
            with self.subTest(text=text):
                self.assertIn('ALTERNATIVE POSITION', self.dimensions(text))


if __name__ == '__main__':
    unittest.main()
