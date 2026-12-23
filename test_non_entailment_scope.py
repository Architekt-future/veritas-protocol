import unittest
from veritas_completeness_checker import ContextCompletenessChecker

class NonEntailmentScopeTests(unittest.TestCase):
    def setUp(self):
        self.c = ContextCompletenessChecker()
    def eligible(self, t):
        return [v[2] for v in self.c._claim_candidates(t)]
    def test_denial_of_entailment(self):
        for t in (
            "З однієї інструкції не випливає, що всі такі відомості втрачаються.",
            "З цього результату не випливає, що жоден механізм не працює.",
            "З наведеної статистики не випливає, що всі оцінки помилкові.",
        ):
            with self.subTest(t=t):
                self.assertEqual(self.eligible(t), [])
    def test_positive_and_independent_assertions_still_eligible(self):
        for t in (
            "З однієї інструкції випливає, що всі такі відомості втрачаються.",
            "З однієї інструкції не випливає, що всі такі відомості втрачаються, але оператор завжди приховує докази.",
            "З однієї інструкції не випливає, що всі такі відомості втрачаються, і оператор завжди приховує докази.",
            "З однієї інструкції не випливає, що всі такі відомості втрачаються; оператор завжди приховує докази.",
            "Вода не випливає з резервуара, всі клапани заблоковано.",
        ):
            with self.subTest(t=t):
                self.assertTrue(self.eligible(t))
    def test_explicit_uncertainty(self):
        for t in (
            "Можливо, між учасниками технологічного середовища ніколи не виникне спільності цінностей.",
            "Можливо, всі результати будуть відтворені.",
            "Perhaps, all results will be reproduced.",
        ):
            with self.subTest(t=t):
                self.assertEqual(self.eligible(t), [])
        for t in (
            "Між учасниками технологічного середовища ніколи не виникне спільності цінностей.",
            "Можливо, всі результати будуть відтворені, але оператор завжди приховує докази.",
            "Можливо, всі результати будуть відтворені, і оператор завжди приховує докази.",
            "Можливо, всі результати будуть відтворені; оператор завжди приховує докази.",
        ):
            with self.subTest(t=t):
                self.assertTrue(self.eligible(t))
