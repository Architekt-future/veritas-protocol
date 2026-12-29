"""Regression: correlation does not entail automatic evidentiary sufficiency."""
import unittest
from veritas_completeness_checker import ContextCompletenessChecker


class CorrelationInferenceScopeTests(unittest.TestCase):
    def setUp(self):
        self.checker = ContextCompletenessChecker()

    def candidates(self, text):
        return [c[2] for c in self.checker._claim_candidates(text)]

    def alternative(self, text):
        text += (" За даними звіту, описано витрати, бо важливо оцінити "
                 "роботу цивільних сервісів та їх доступність для жителів громади.")
        return next((d for d in self.checker.analyze(text)['missing_dimensions']
                     if d['dimension_en'] == 'ALTERNATIVE POSITION'), None)

    def test_uk_epistemic_non_entailment(self):
        for text in (
            "Ці виміри можуть корелювати. Але жоден не є автоматичним доказом іншого.",
            "Ці показники корелюють між собою. Проте жоден із них не є самодостатнім доказом іншого.",
            "Такі критерії здатні корелювати. Однак жоден з цих критеріїв не є автоматичним доказом іншого.",
        ):
            with self.subTest(text=text):
                self.assertEqual(self.candidates(text), [])
                self.assertIsNone(self.alternative(text))

    def test_independent_metric_name(self):
        text = "Ці метрики корелюють. Жоден із них не є самодостатнім доказом іншого."
        self.assertEqual(self.candidates(text), [])
        text = "Ці показники можуть корелювати. Жоден сам по собі не доводить іншого."
        self.assertEqual(self.candidates(text), [])
        text = "Ці показники корелюють. Жоден із них не доводить автоматично іншого."
        self.assertEqual(self.candidates(text), [])

    def test_english(self):
        for text in (
            "These indicators may correlate. But none is automatic proof of another.",
            "These metrics correlate with each other. However, none of them is sufficient proof of any other.",
            "Such criteria can correlate. None automatically proves another.",
        ):
            with self.subTest(text=text):
                self.assertEqual(self.candidates(text), [])
                self.assertIsNone(self.alternative(text))

    def test_bare_or_remote_inference_remains_eligible(self):
        claim = "Але жоден не є автоматичним доказом іншого."
        for prefix in ("", "Ці показники можуть корелювати. Окремо опубліковано новину. ",
                       "Ці депутати можуть корелювати. ", "Ці виміри не можуть корелювати. ",
                       "Чи можуть ці виміри корелювати? "):
            with self.subTest(prefix=prefix):
                self.assertIn(claim, self.candidates(prefix + claim))

    def test_empirical_denial_and_affirmation_preserved(self):
        for claim in (
            "Жоден не є доказом іншого.",
            "Жоден не є автоматичним доказом злочину.",
            "Жоден не доводить іншого.",
            "Жоден є автоматичним доказом іншого.",
            "Жоден із цих показників не виявив порушення.",
            "Жоден посадовець не виконав обіцянки.",
            "Жоден свідок не підтвердив напад.",
            "None is evidence of another.",
            "None is automatic proof of fraud.",
            "None of the officials reported the breach.",
            "None of the metrics detected the failure.",
        ):
            lead = "These metrics may correlate." if claim.startswith("None") else "Ці показники можуть корелювати."
            with self.subTest(claim=claim):
                self.assertIn(claim, self.candidates(lead + " " + claim))
                self.assertIsNotNone(self.alternative(lead + " " + claim))

    def test_same_clause_and_subsequent_cues_remain_eligible(self):
        claim = "Але жоден не є автоматичним доказом іншого."
        lead = "Ці виміри можуть корелювати. "
        for joined in (
            lead + claim + " Оператор завжди приховує докази.",
            lead + claim.rstrip('.') + ", але оператор завжди приховує докази.",
            lead + claim.rstrip('.') + " і уряд завжди приховує докази.",
            lead + claim.rstrip('.') + "; оператор завжди приховує докази.",
        ):
            with self.subTest(joined=joined):
                self.assertTrue(any("завжди" in c for c in self.candidates(joined)))
        self.assertTrue(self.candidates(
            "These indicators correlate. None is automatic proof of another, but the operator always hides reports."))

    def test_unrelated_source_signal_preserved(self):
        text = ("Уряд описує ситуацію, але фактичне джерело не наведено. Ці показники можуть корелювати. "
                "Жоден не є автоматичним доказом іншого. Додатковий текст містить загальний опис "
                "виконання робіт і перебігу подій для місцевих мешканців громади.")
        result = self.checker.analyze(text)
        self.assertTrue(any(d['dimension_en'] == 'SOURCE' for d in result['missing_dimensions']))
        self.assertFalse(any(d['dimension_en'] == 'ALTERNATIVE POSITION' for d in result['missing_dimensions']))


if __name__ == '__main__':
    unittest.main()
