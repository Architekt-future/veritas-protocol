"""Regression controls for scoped source identity and interested-party attribution."""
import unittest
from veritas_laundered_claim import LaunderedClaimDetector


class SourceContextScopeTests(unittest.TestCase):
    def setUp(self):
        self.detector = LaunderedClaimDetector()

    def check_clean_source(self, text):
        result = self.detector.analyze(text)
        self.assertEqual(result.conflict_sources, [], result)

    def test_generic_titles_do_not_establish_party(self):
        examples = [
            "Майбутній речник Білого дому Майк Волц публічно допускав застосування щодо Куби логіки, подібної до використаної у венесуельській операції. Він не стверджував, що військове втручання гарантоване.",
            "Речник університету розповів про програму досліджень. Нова лекція вже доступна онлайн.",
            "Речник компанії Alfa заявив, що новий офіс відкрито. Новина підтверджена.",
            "Прес-служба компанії повідомила про новий офіс. Незалежний лікар сказав, що препарат безпечний.",
            "The company spokesperson said the conference would soon start. The manufacturer attended.",
            "A spokesman said the conference would be held tomorrow. The product is completely safe.",
        ]
        for text in examples:
            with self.subTest(text=text):
                self.check_clean_source(text)

    def test_third_party_product_not_own_source(self):
        examples = [
            "Речник компанії Acme заявив, що препарат конкурента безпечний. Це передає незалежне видання.",
            "Acme spokesperson says Beta's product is safe; no independent source was cited.",
            "The manufacturer said Beta's product is completely safe. No risks were reported.",
            "The spokesperson said that another company's product is completely safe. The conference continued.",
        ]
        for text in examples:
            with self.subTest(text=text):
                self.check_clean_source(text)

    def test_bare_or_third_party_denial_does_not_establish_party(self):
        examples = [
            "Речниця музею Олена заперечила причетність Івана до інциденту. Це незалежний освітній звіт.",
            "Museum spokesperson Alice denied Bob's involvement in the incident. A reporter documented the statement.",
            "Acme spokesman denied involvement in the accident. A formal inquiry was announced.",
            "Речник уряду заперечив звинувачення невідомої сторони. Усі відомості поки неповні.",
        ]
        for text in examples:
            with self.subTest(text=text):
                self.check_clean_source(text)

    def test_own_corporate_safety_claim_remains_detectable(self):
        for text, party in (
            ("Виробник заявив, що його препарат є абсолютно безпечним. Інших джерел тут немає.", "виробник/компанія (власний продукт)"),
            ("Речник компанії Alfa заявив, що їхній препарат є абсолютно безпечним. Інших джерел тут немає.", "alfa"),
            ("Acme spokesperson said its product is completely safe. No risks were reported.", "acme"),
            ("The manufacturer said the product is completely safe. No risks were reported.", "manufacturer/company (own product)"),
        ):
            with self.subTest(text=text):
                result = self.detector.analyze(text)
                self.assertIn(party, result.conflict_sources, result)
                if text.startswith(("Acme", "The manufacturer")):
                    self.assertEqual(result.verdict, "LAUNDERED_CLAIM")
                    self.assertGreaterEqual(result.score, .35)

    def test_corrob_named_state_and_corporate_source_remains(self):
        for text, party in (
            ("Уряд звинувачують у приховуванні доказів. Речник уряду заперечив звинувачення та заявив, що всі дії повністю законні. Дані незалежних спостерігачів не наведено.", "уряд"),
            ("Речник Кремля заявив, що переговори почнуться завтра. Це передає агентство. Усі джерела наведені у звіті.", "кремль"),
            ("Кремль заявив, що переговори почнуться завтра. Це передає агентство. Усі джерела наведені у звіті.", "кремль"),
            ("Компанію Novatek звинувачують у забрудненні води. Novatek заявила, що система очищення справна.", "novatek"),
            ("The company Acme was accused of pollution. According to Acme, the water is safe.", "acme"),
            ("Acme was accused of pollution. Acme spokesman denied involvement in the accident. A formal inquiry was announced.", "acme"),
            ("Acme spokesman denied its involvement in the accident. A formal inquiry was announced.", "acme"),
        ):
            with self.subTest(text=text):
                result = self.detector.analyze(text)
                self.assertIn(party, result.conflict_sources, result)


if __name__ == "__main__":
    unittest.main()
