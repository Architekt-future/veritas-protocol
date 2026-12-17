"""Regression coverage for conditional statements about preserving oversight."""
import unittest
from veritas_axiom_guard import AxiomGuard


def vacuum(text):
    return any(p["name"] == "VACUUM_DECLARATION"
               for p in AxiomGuard().analyze(text)["axiom_patterns"])


class VacuumConditionalFallbackTests(unittest.TestCase):
    def test_retaining_a_check_is_not_a_vacuum_declaration(self):
        for text in (
            "Зайві перевірки можна прибрати. Потрібні можна передати іншим механізмам, якщо ті забезпечують належний контроль. Якщо такої заміни немає, варто залишити вибірковий людський нагляд.",
            "Але якщо етап перевірки нема чим замінити, слід зберегти нагляд.",
            "Якщо поки заміни немає, потрібно продовжити ручні перевірки у звичайному режимі.",
            "Навіть якщо нічого не прийшло на зміну, варто підтримати незалежний громадський контроль.",
        ):
            with self.subTest(text=text):
                self.assertFalse(vacuum(text))

    def test_direct_and_mixed_statements_still_match(self):
        for text in (
            "Заміни немає, тож ця установа діє без визначених правил уже тривалий час.",
            "У країні утворився нормативний вакуум, і він поширюється на всі процедури.",
            "Якщо стару процедуру скасують, заміни немає і це вже впливає на наші установи.",
            "Якщо заміни немає, то й намагатися щось перевірити не варто: краще нічого не робити.",
            "Якщо заміни немає, слід зберегти нагляд. Для іншої установи заміни немає, і вона втратила підзвітність.",
            "Якщо у сфері виникає правовий вакуум, слід зберегти незалежний нагляд за цією установою.",
            "There is no replacement for the existing national accountability system.",
        ):
            with self.subTest(text=text):
                self.assertTrue(vacuum(text))


if __name__ == "__main__":
    unittest.main()
