"""Regression cases for local qualification of individual strong-claim cues."""
import unittest
from veritas_completeness_checker import ContextCompletenessChecker


class StatementScopeTests(unittest.TestCase):
    DOCUMENT = "Спільна декларація не зобов'язана була охоплювати всі конфлікти світу."
    THREAT = "В іншому — відомості про потенційну спроможність і заявлена загроза використовуються в обґрунтуванні застосування сили."
    JUDGMENT = ("Ми не маємо доступу до повного комплексу розвідданих, не встановлюємо "
                "остаточно винних у сербських вибухах і не робимо висновку, що американську "
                "операцію спричинила особиста прихильність або антипатія.")

    def setUp(self):
        self.checker = ContextCompletenessChecker()

    def candidates(self, text):
        return [v[2] for v in self.checker._claim_candidates(text)]

    def test_negated_document_coverage(self):
        for text in (
            self.DOCUMENT,
            "Доповідь не була зобов’язана описувати всі обставини.",
            "Звіт не зобовʼязаний був перелічувати всі спостереження.",
            "Документ не був зобов'язаний згадувати всі події.",
        ):
            with self.subTest(text=text):
                self.assertEqual(self.candidates(text), [])

    def test_document_coverage_retains_positive_and_legal_agent_claims(self):
        for text in (
            "Спільна декларація охоплює всі конфлікти світу.",
            "Спільна декларація зобов'язана охоплювати всі конфлікти світу.",
            "Уряд не зобов'язаний був розкривати всі документи.",
            "Документ не зобов'язаний був виконати всі вимоги.",
            "Всі держави порушили домовленість.",
            "Звіт не зобов'язаний описувати свою методику, всі установи приховують дані.",
        ):
            with self.subTest(text=text):
                self.assertTrue(self.candidates(text))

    def test_attributed_threat_used_as_justification(self):
        for text in (
            self.THREAT,
            "Заявлена загроза використовується в обґрунтуванні рішення.",
            "Декларована загроза використовується для обґрунтування обмежень.",
            "Заявлена загроза використовується як обґрунтування політики.",
        ):
            with self.subTest(text=text):
                self.assertEqual(self.candidates(text), [])

    def test_attribution_does_not_exempt_actual_threat(self):
        for text in (
            "Заявлена загроза є беззаперечною.",
            "Заявлена загроза була неминучою.",
            "Загроза використовується в обґрунтуванні рішення.",
            "Заявлена загроза і справжня загроза від уряду загострилися.",
        ):
            with self.subTest(text=text):
                self.assertTrue(self.candidates(text))

    def test_negated_final_judgment(self):
        for text in (
            self.JUDGMENT,
            "Ми не встановлюємо остаточно винних у події.",
            "Автор не визначає остаточно причини збою.",
            "Ми не визначаємо остаточно мотиви учасників.",
        ):
            with self.subTest(text=text):
                self.assertEqual(self.candidates(text), [])

    def test_affirmative_final_judgment_remains_eligible(self):
        for text in (
            "Ми встановлюємо остаточно винних у події.",
            "Ми остаточно визначаємо винних у події.",
            "Ми не встановлюємо остаточно безпечний стан системи.",
            "Ми не визначаємо причину, остаточно забороняють доступ.",
        ):
            with self.subTest(text=text):
                self.assertTrue(self.candidates(text))

    def test_independent_assertions_not_suppressed(self):
        allegation = "всі політики обманюють."
        for first in (self.DOCUMENT, self.THREAT, "Ми не встановлюємо остаточно винних у події."):
            for join in (". ", ", але ", "; ", ", і "):
                text = first[:-1] + join + allegation
                with self.subTest(text=text):
                    self.assertTrue(any(allegation in c for c in self.candidates(text)))
        text = "Заявлена загроза використовується в обґрунтуванні, яке завжди приховує докази."
        self.assertTrue(any("завжди" in c for c in self.candidates(text)))
        text = "Не встановлюємо остаточно винних, але всі політики обманюють."
        self.assertTrue(any("всі політики" in c for c in self.candidates(text)))

    def test_end_to_end_advisory_remains_for_real_categorical_claim(self):
        background = (" За даними звіту, описано роботу установ, витрати та масштаби діяльності, "
                      "бо важливо оцінити роботу і результат для громадян.")
        text = " ".join((self.DOCUMENT, self.THREAT, self.JUDGMENT)) + background
        result = self.checker.analyze(text)
        self.assertEqual(result["completeness_score"], 0)
        claim = "Уряд завжди приховує докази від громадян."
        result = self.checker.analyze(text + " " + claim)
        self.assertTrue(any(d["dimension_en"] == "ALTERNATIVE POSITION" and claim in d["claim_excerpt"]
                            for d in result["missing_dimensions"]))


if __name__ == "__main__":
    unittest.main()
