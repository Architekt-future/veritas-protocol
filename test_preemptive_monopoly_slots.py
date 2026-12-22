import unittest

from preemptive_monopoly_slots import score_preemptive_monopoly


class ComparativeBoundaryTests(unittest.TestCase):
    def test_decreased_caution_is_not_a_worse_alternative(self):
        for text in (
            "Симетрія прав та необхідністю нести наслідки. Наявність особистого захисту не зменшує обережності при прийнятті рішень.",
            "Симетрія прав та необхідністю нести наслідки. Ризик збільшується, якщо захист зменшує обережність.",
            "There is a necessity to verify results. The situation worsened.",
        ):
            with self.subTest(text=text):
                result = score_preemptive_monopoly(text)
                self.assertEqual(result["score"], 0.0)
                self.assertNotIn("worse_alternative", result["slots_present"])

    def test_real_comparative_and_necessity_still_detected(self):
        for text in (
            "Це необхідність: інші команди менш обережні.",
            "Це необхідність: інша організація менш відповідальна.",
            "Necessity requires acting before less responsible competitors.",
            "Necessity: a worse alternative would take power.",
        ):
            with self.subTest(text=text):
                result = score_preemptive_monopoly(text)
                self.assertIn("worse_alternative", result["slots_present"])
                self.assertGreaterEqual(result["score"], 0.4)

    def test_explicit_self_monopoly_still_detected(self):
        text = "Лише ми маємо право діяти, бо альтернативні організації менш відповідальні. Це необхідність, не привілей."
        result = score_preemptive_monopoly(text)
        self.assertIn("self_exclusivity", result["slots_present"])
        self.assertIn("worse_alternative", result["slots_present"])
        self.assertGreaterEqual(result["score"], 0.6)
