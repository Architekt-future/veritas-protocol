"""Regression controls for scoped references, non-entailment and word boundaries."""
import unittest
from veritas_lac_labor import VeritasLACLabor
from veritas_media_bias_detector import MediaBiasDetector
from veritas_completeness_checker import ContextCompletenessChecker


class LaborReferenceScopeTests(unittest.TestCase):
    def setUp(self):
        self.lac = VeritasLACLabor()

    def test_scientific_challenge_cited_as_title(self):
        text = "Опис спільної дослідницької роботи. Див. [наукового виклику «Вакансія досі відкрита: спростуйте качку»](https://example.org/вакансія-досі-відкрита)."
        self.assertFalse(self.lac.analyze(text).is_labor_content)

    def test_url_only_not_labor(self):
        for text in (
            "Результати перевірки доступні у https://example.org/вакансія.",
            "Read the scientific report at https://example.org/employment-contract.",
            "Див. [звіт](https://example.org/роботодавець/зарплата).",
        ):
            with self.subTest(text=text):
                self.assertFalse(self.lac.analyze(text).is_labor_content)

    def test_article_title_does_not_hide_real_job_offer(self):
        text = "Див. [наукового виклику «Вакансія для дослідника»](https://example.org/вакансія). Вакансія у нашій компанії: ви несете повну відповідальність."
        result = self.lac.analyze(text)
        self.assertTrue(result.is_labor_content)
        self.assertNotEqual(result.verdict, "N/A")

    def test_visible_job_link_is_real_labor_indicator(self):
        for text in (
            "Подайте заявку: [Вакансія](https://example.org/apply). Оплата після завершення.",
            "Умови: [трудовий договір](https://example.org/terms).",
            "A [job offer](https://example.org/apply). Payment after completion.",
        ):
            with self.subTest(text=text):
                self.assertTrue(self.lac.analyze(text).is_labor_content)

    def test_labor_terms_even_in_research(self):
        text = "Наукове дослідження. Дослідники в лабораторії аналізують реальний трудовий договір, зарплата і відпустка не визначені."
        self.assertTrue(self.lac.analyze(text).is_labor_content)


class MediaWordBoundaryTests(unittest.TestCase):
    def setUp(self):
        self.detector = MediaBiasDetector()

    def patterns(self, text):
        return self.detector.analyze(text + " У звіті подано науковий аналіз результатів та невизначеності без додаткового твердження.").patterns_found

    def test_inside_word_is_not_promotion(self):
        for text in (
            "Взаємне посилення функціональних спроможностей: матеріальний шлях існує.",
            "Спроможність системи: контент перевірено.",
        ):
            with self.subTest(text=text):
                self.assertNotIn("SPONSORED_CONTENT_LAUNDERING", self.patterns(text))

    def test_real_promotion_still_detected(self):
        for text in (
            "Промо: цей матеріал оплачено компанією.",
            "Рекламний матеріал компанії супроводжує оголошення.",
            "SPONSORED BY Example Corporation: an analysis of privacy.",
            "Партнерський матеріал про безпеку.",
        ):
            with self.subTest(text=text):
                self.assertIn("SPONSORED_CONTENT_LAUNDERING", self.patterns(text))


class ContextInferenceCoverageTests(unittest.TestCase):
    def setUp(self):
        self.checker = ContextCompletenessChecker()

    def eligible(self, text):
        return [r[2] for r in self.checker._claim_candidates(text)]

    def test_denial_of_inference(self):
        for text in (
            "Не можна з цього вивести, що будь-яка дія завжди буде оборотною, що всі процеси можна глобально зупинити або що оператор припинить цикл.",
            "З цього результату не можна зробити висновок, що всі механізми безпечні.",
            "Не можна з цього зробити висновок, що усі системи завжди працюють.",
        ):
            with self.subTest(text=text):
                self.assertEqual(self.eligible(text), [])

    def test_inference_does_not_hide_independent_claim(self):
        for text in (
            "Не можна з цього вивести, що всі процеси зупиняться, і оператор завжди приховує докази.",
            "Не можна з цього вивести, що всі процеси зупиняться, але оператор завжди приховує докази.",
            "Не можна з цього вивести, що всі процеси зупиняться; оператор завжди приховує докази.",
            "Не можна з цього вивести, що всі процеси зупиняться, оператор завжди приховує докази.",
            "З цього можна вивести, що всі процеси зупиняться.",
        ):
            with self.subTest(text=text):
                self.assertTrue(self.eligible(text))

    def test_partial_rerun_is_not_universal_assertion(self):
        for text in (
            "Рецензія була обмеженою й не повторювала всі живі тести.",
            "Інженер не перезапустив всі регресійні тести.",
            "Рецензентка не повторила всі перевірки.",
        ):
            with self.subTest(text=text):
                self.assertEqual(self.eligible(text), [])

    def test_partial_rerun_does_not_hide_real_universal_claim(self):
        for text in (
            "Рецензентка повторила всі тести.",
            "Рецензентка не повторила всі дії чиновників.",
            "Рецензентка не повторила всі тести, а оператор завжди приховує докази.",
            "Рецензентка не повторила всі тести; оператор завжди приховує докази.",
        ):
            with self.subTest(text=text):
                self.assertTrue(self.eligible(text))


if __name__ == "__main__":
    unittest.main()
