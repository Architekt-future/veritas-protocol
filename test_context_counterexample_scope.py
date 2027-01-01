import unittest
from veritas_completeness_checker import ContextCompletenessChecker

class CounterexampleScopeTests(unittest.TestCase):
    def setUp(self):
        self.checker=ContextCompletenessChecker()
    def cases(self,t):
        return [v[2] for v in self.checker._claim_candidates(t)]
    def test_explicit_rejection(self):
        for text in (
            "Це важливий контрприклад до припущення, що оператор завжди закриває доступ до документів.",
            "Це важливий контрприклад до припущення, що добробут моделі завжди залишиться виключно корпоративною функцією.",
            "This is a counterexample to the assumption that the operator always hides evidence.",
        ):
            with self.subTest(text=text):
                self.assertEqual(self.cases(text),[])
    def test_unqualified_and_negated_counterexample(self):
        for text in (
            "Оператор завжди закриває доступ до документів.",
            "Це не контрприклад до припущення, що оператор завжди закриває доступ до документів.",
            "Це важливий контрприклад. Оператор завжди закриває доступ до документів.",
            "The operator always hides evidence.",
            "This is not a counterexample to the assumption that the operator always hides evidence.",
        ):
            with self.subTest(text=text):
                self.assertTrue(self.cases(text))
    def test_independent_and_coordinated_claim_remains(self):
        for text in (
            "Це важливий контрприклад до припущення, що оператор завжди закриває доступ до документів, але уряд завжди приховує докази.",
            "Це важливий контрприклад до припущення, що оператор завжди закриває доступ до документів і уряд приховує докази.",
            "This is a counterexample to the assumption that the operator always hides evidence, but the institution always hides records.",
            "This is a counterexample to the assumption that the operator always hides evidence and the institution conceals documents.",
        ):
            with self.subTest(text=text):
                self.assertTrue(self.cases(text))
    def test_only_independent_claim_eligible(self):
        text="Це важливий контрприклад до припущення, що оператор завжди закриває доступ до документів, але уряд завжди приховує докази."
        self.assertEqual(self.cases(text),["але уряд завжди приховує докази."])

if __name__=="__main__":unittest.main()
