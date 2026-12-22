import unittest

from veritas_completeness_checker import ContextCompletenessChecker


class AlternativePositionTests(unittest.TestCase):
    def setUp(self):
        self.checker = ContextCompletenessChecker()

    def result(self, lead):
        background = (" За даними оператора, наведено спостереження за роботою "
                      "цивільних сервісів. Звіт також описує витрати, бо важливо оцінити "
                      "доступність послуг для мешканців громади.")
        return self.checker.analyze(lead + background)

    def alternative(self, lead):
        return next((d for d in self.result(lead)['missing_dimensions']
                     if d['dimension_en'] == 'ALTERNATIVE POSITION'), None)

    def test_categorical_claim_without_alternative_has_excerpt(self):
        sentence = "Залізничне сполучення завжди відновлюється повністю."
        self.assertEqual(self.alternative(sentence)['claim_excerpt'], sentence)

    def test_negated_entailment(self):
        self.assertIsNone(self.alternative(
            "Це не доводить, що всі цивільні послуги повернулися до звичного режиму."))

    def test_rejected_reason_does_not_assert_universal_object(self):
        for phrase in ("Це не привід відхиляти всі його пропозиції.",
                       "Це не підстава скасовувати всі рейси."):
            with self.subTest(phrase=phrase):
                self.assertIsNone(self.alternative(phrase))

    def test_affirmative_reason_still_flags_universal_object(self):
        sentence = "Це привід відхиляти всі його пропозиції."
        self.assertEqual(self.alternative(sentence)['claim_excerpt'], sentence)

    def test_rejected_reason_does_not_hide_separate_claim(self):
        self.assertEqual(self.alternative(
            "Це не привід відхиляти всі його пропозиції, "
            "але оператор завжди приховує затримки.")['claim_excerpt'],
            "але оператор завжди приховує затримки.")

    def test_rejected_reason_does_not_mask_non_universal_cue(self):
        sentence = "Це не привід вважати остаточно підтвердженим результат."
        self.assertEqual(self.alternative(sentence)['claim_excerpt'], sentence)

    def test_negated_universal(self):
        self.assertIsNone(self.alternative(
            "Реальність не завжди погоджується бути булевою змінною."))

    def test_conditional_scenario(self):
        self.assertIsNone(self.alternative(
            "Якщо публікація загрожує репутації, організація може обрати мовчання. "
            "Особливо якщо зворотний зв'язок сприймається як загроза."))

    def test_hypothetical_does_not_hide_separate_claim(self):
        sentence = "Оператор завжди приховує затримки."
        self.assertEqual(self.alternative(
            "Якщо рейс скасовано, можливий резервний автобус. " + sentence)['claim_excerpt'],
            sentence)

    def test_condition_does_not_hide_assertion_before_it(self):
        self.assertIsNotNone(self.alternative(
            "Оператор завжди подає звіт, якщо отримав повідомлення про збій."))

    def test_later_assertion_in_contrast_clause_is_not_hidden(self):
        self.assertEqual(self.alternative(
            "Не всі рейси скасовано, але оператор завжди приховує затримки.")['claim_excerpt'],
            "але оператор завжди приховує затримки.")

    def test_concrete_related_alternative(self):
        self.assertIsNone(self.alternative(
            "Залізничне сполучення завжди відновлюється повністю. "
            "Інше пояснення: залізничне сполучення відновилося лише частково."))

    def test_unrelated_transition_is_not_an_alternative(self):
        self.assertIsNotNone(self.alternative(
            "Залізничне сполучення завжди відновлюється повністю. "
            "Водночас ця публікація має заголовок."))

    def test_distant_counterposition_does_not_cover_local_claim(self):
        self.assertIsNotNone(self.alternative(
            "Опоненти вважають, що залізничне сполучення відновлено частково. "
            "Це повідомлення заархівували. Далі наведено стан на іншу дату. "
            "Залізничне сполучення завжди відновлюється повністю."))

    def test_english(self):
        self.assertIsNone(self.alternative(
            "This does not prove that all passenger services resumed."))
        sentence = "Passenger rail always recovers completely."
        self.assertEqual(self.alternative(sentence)['claim_excerpt'], sentence)

    def test_preprint_status_contrast_is_not_a_categorical_assertion(self):
        self.assertIsNone(self.alternative(
            "На момент написання цієї статті ми розглядаємо результат як заявлене доведення, "
            "що потребує незалежної перевірки, а не як остаточно визнане розв'язання задачі тисячоліття."))

    def test_affirmed_status_is_still_checked(self):
        claim = "Ми розглядаємо результат як остаточно визнане розв'язання."
        self.assertEqual(self.alternative(claim)['claim_excerpt'], claim)
        claim = "We regard the result as a definitively established conclusion."
        self.assertEqual(self.alternative(claim)['claim_excerpt'], claim)

    def test_negated_english_description(self):
        self.assertIsNone(self.alternative(
            "We treat the result as a preprint, not as a definitively established conclusion."))

    def test_rejected_requirement_is_not_endorsed(self):
        self.assertIsNone(self.alternative(
            "Було б помилкою вимагати, щоб кожна людина могла самостійно реконструювати всі результати, "
            "якими послуговується."))
        self.assertIsNone(self.alternative(
            "It would be wrong to require that one author reproduce all results."))

    def test_real_requirement_is_still_checked(self):
        self.assertIsNotNone(self.alternative(
            "Кожна людина має самостійно реконструювати всі результати, якими послуговується."))

    def test_ability_does_not_assert_outcome(self):
        self.assertIsNone(self.alternative("Організація може публікувати всі результати відкрито."))
        self.assertIsNone(self.alternative("The organization could publish all results openly."))
        self.assertIsNotNone(self.alternative("Організація публікує всі результати відкрито."))

    def test_local_qualifier_does_not_hide_unrelated_assertion(self):
        claim = "але оператор завжди приховує затримки."
        for lead in (
            "Результат подано як попередній, а не як остаточно визнаний, ",
            "Організація може публікувати всі результати, ",
            "Було б помилкою вимагати, щоб автор реконструював всі результати, ",
        ):
            with self.subTest(lead=lead):
                self.assertEqual(self.alternative(lead + claim)['claim_excerpt'], claim)
        self.assertIsNotNone(self.alternative(
            "Організація може публікувати звіти, і вона завжди приховує затримки."))

    def test_universal_object_of_negated_proposal(self):
        for sentence in (
            "Ми не пропонуємо переносити всі ці значення на мовні моделі.",
            "Ми не пропонуємо відкликати всі звіти.",
            "We do not propose to withdraw all reports.",
            "The group doesn’t propose to withdraw all reports.",
        ):
            with self.subTest(sentence=sentence):
                self.assertIsNone(self.alternative(sentence))

    def test_affirmed_proposal_and_universal_claim_still_checked(self):
        for sentence in (
            "Ми пропонуємо переносити всі ці значення на мовні моделі.",
            "We propose to withdraw all reports.",
            "Ми не пропонуємо переносити значення, і всі моделі діють однаково.",
        ):
            with self.subTest(sentence=sentence):
                self.assertEqual(self.alternative(sentence)['claim_excerpt'], sentence)

    def test_negated_proposal_does_not_hide_later_assertion(self):
        claim = "але оператор завжди приховує затримки."
        text = "Ми не пропонуємо відкликати всі звіти, " + claim
        self.assertEqual(self.alternative(text)['claim_excerpt'], claim)
        self.assertIsNotNone(self.alternative(
            "Ми не пропонуємо відкликати всі звіти й завжди звинувачуємо оператора."))

    def test_denial_of_guaranteed_entitlement_is_not_a_denial_of_possibility(self):
        sentence = "Жоден автор не має гарантованого права перебувати на першій сторінці Google."
        self.assertIsNone(self.alternative(sentence))
        for claim in (
            "Жоден автор не потрапляє на першу сторінку Google.",
            "Жоден автор не має права потрапити на першу сторінку Google.",
            "Всі автори мають гарантоване право потрапити на першу сторінку Google.",
            "Жоден автор не має гарантованого права на відповідь і оператор завжди приховує затримки.",
        ):
            with self.subTest(claim=claim):
                self.assertEqual(self.alternative(claim)['claim_excerpt'], claim)

    def test_immediate_comparative_rejoinder_is_an_alternative(self):
        setup = "Зрештою, всі автори рівні."
        rejoinder = "Але, схоже, деякі мають більше шансів бути проіндексованими."
        self.assertIsNone(self.alternative(setup + "\n\n" + rejoinder))
        self.assertEqual(self.alternative(setup)['claim_excerpt'], setup)
        self.assertEqual(self.alternative(setup + " Але дискусія триває.")['claim_excerpt'], setup)
        self.assertEqual(self.alternative(
            setup + " Але деякі видавці мають більше шансів отримати нагороду.")['claim_excerpt'], setup)
        bare_claim = "Оператор завжди приховує затримки."
        self.assertEqual(self.alternative(
            setup + " " + rejoinder + " " + bare_claim)['claim_excerpt'], bare_claim)

    def test_acknowledgement_of_attack_is_locally_contextualized(self):
        article = (
            "Напад у 2026 році справді відбувся. Загроза особистій безпеці не вигадана. "
            "Водночас вона не пояснює початок діяльності, яка передувала їй на роки.")
        self.assertIsNone(self.alternative(article))
        self.assertIsNone(self.alternative(
            "Атака дійсно відбулася. Загроза безпеці не вигадана. "
            "Однак це не доводить іншої причини."))
        # A nearby attack acknowledgment must not mask a later strong claim.
        claim = "Оператор завжди приховує затримки."
        self.assertEqual(self.alternative(article + " " + claim)['claim_excerpt'], claim)

    def test_security_claim_without_grounding_or_qualification_is_checked(self):
        claim = "Загроза особистій безпеці не вигадана."
        for context in (
            claim,
            "Напад у 2026 році справді відбувся. " + claim,
            claim + " Водночас вона не пояснює початок діяльності.",
            "Збори справді відбулися. " + claim + " Однак це не пояснює інших подій.",
            "Напад ще не встановлено. " + claim + " Водночас вона не пояснює мотиву.",
            "Напад нібито справді відбувся. " + claim + " Однак це не пояснює мотиву.",
        ):
            with self.subTest(context=context):
                self.assertEqual(self.alternative(context)['claim_excerpt'], claim)
        other = "Загроза особистій безпеці неминуча."
        self.assertEqual(self.alternative(
            "Напад справді відбувся. " + other +
            " Водночас вона не пояснює попередніх рішень.")['claim_excerpt'], other)

    def test_rejected_explanation_is_not_endorsed(self):
        self.assertIsNone(self.alternative(
            "Не тому, що гроші ніколи не брешуть. "
            "А тому, що витрачати їх на неправдивий сигнал дорожче."))
        self.assertIsNone(self.alternative(
            "Not because money always tells the truth. "
            "But because costly signals are observable."))

    def test_naked_or_independent_categorical_claim_remains_checked(self):
        for claim in (
            "Гроші ніколи не брешуть.",
            "Не тому, що гроші ніколи не брешуть.",
            "Оператор завжди приховує затримки.",
        ):
            self.assertEqual(self.alternative(claim)['claim_excerpt'], claim)
        claim = "Оператор завжди приховує затримки."
        self.assertEqual(self.alternative(
            "Не тому, що гроші ніколи не брешуть. "
            "А тому, що дорогі сигнали доступні для спостереження. " +
            claim)['claim_excerpt'], claim)
        self.assertIsNotNone(self.alternative(
            "Не тому, що гроші ніколи не брешуть, і оператор завжди приховує затримки. "
            "А тому, що дорогі сигнали доступні для спостереження."))

    def test_excerpt_is_bounded(self):
        text = "Оператор завжди стверджує, що " + "ситуація " * 44 + "контрольована."
        excerpt = self.alternative(text)['claim_excerpt']
        self.assertLessEqual(len(excerpt), 240)
        self.assertTrue(excerpt.endswith('…'))

    def test_explicit_functional_distinction_has_local_context(self):
        lead = ("Традиційний інженерний процес передбачає щонайменше три різні функції:\n"
                "- формулювання функціональних вимог;\n"
                "- генерацію технічного рішення;\n"
                "- встановлення відповідності рішення реальним умовам експлуатації.\n\n"
                "Вони ніколи не були тотожними.")
        self.assertIsNone(self.alternative(lead))
        self.assertIsNone(self.alternative(
            "The process contains distinct functions:\n"
            "• specification;\n• design;\n• validation.\n"
            "They have never been identical."))

    def test_nonidentity_without_distinct_enumeration_is_checked(self):
        claim = "Вони ніколи не були тотожними."
        for prefix in (
            "",
            "Маємо різні організації:\n- перша;\n- друга.\n",
            "Це не різні функції:\n- перша;\n- друга.\n",
            "Можливо, це різні функції:\n- перша;\n- друга.\n",
            "Різні функції:\n- одна.\n",
            "Різні функції:\n- перша;\n- перша.\n",
            "Різні функції:\n- перша;\n- друга.\nНадійшло інше повідомлення. ",
        ):
            with self.subTest(prefix=prefix):
                self.assertEqual(self.alternative(prefix + claim)['claim_excerpt'], claim)

    def test_functional_list_does_not_exempt_other_universal_claims(self):
        prefix = "Розрізняємо різні ролі:\n- розробник;\n- перевіряльник.\n"
        for claim in (
            "Вони ніколи не виконували своїх зобов’язань.",
            "Вони ніколи не були тотожними і завжди обманювали.",
            "Вони ніколи не були тотожними, бо оператор приховує дані.",
        ):
            with self.subTest(claim=claim):
                self.assertEqual(self.alternative(prefix + claim)['claim_excerpt'], claim)
        claim = "Оператор завжди приховує затримки."
        self.assertEqual(self.alternative(
            prefix + "Вони ніколи не були тотожними. " + claim)['claim_excerpt'], claim)

    def test_epistemic_standard_is_extended_symmetrically(self):
        claim = "Від громадянина вимагають відрізняти реальність від містичних обіцянок."
        context = " Цілком справедлива вимога. Можливо, варто поширити її і на державне управління."
        self.assertIsNone(self.alternative(claim + context))
        self.assertIsNone(self.alternative(
            "Від громадян вимагають перевіряти факти. Справедлива вимога. "
            "Варто поширити її також на посадовців."))
        other = "Оператор завжди приховує затримки."
        self.assertEqual(self.alternative(claim + context + " " + other)['claim_excerpt'], other)

    def test_requirement_without_normative_symmetry_is_checked(self):
        claim = "Від громадянина вимагають відрізняти реальність від містичних обіцянок."
        for suffix in ("", " Цілком справедлива вимога.",
                       " Можливо, варто поширити її і на державне управління.",
                       " Цілком справедлива вимога. Інша тема. Варто поширити її і на державу."):
            with self.subTest(suffix=suffix):
                self.assertEqual(self.alternative(claim + suffix)['claim_excerpt'], claim)
        other = "Від громадянина вимагають сплатити гроші."
        context = " Цілком справедлива вимога. Варто поширити її і на державу."
        self.assertEqual(self.alternative(other + context)['claim_excerpt'], other)
        # 'вимагають' remains the existing strong cue, without broad masking.
        self.assertIsNotNone(self.alternative(
            "Посадовці вимагають перевіряти факти. Справедлива вимога. "
            "Варто поширити її також на посадовців."))

    def test_traceable_document_identifiers_count_as_source_markers(self):
        background = (" Міністерство аналізує запропоноване регулювання та витрати "
                      "у різних адміністративних процедурах, щоб уточнити можливі наслідки "
                      "для громадян у кількох ситуаціях, які були предметом обговорення "
                      "під час парламентського засідання і потребують подальшого "
                      "порівняння та незалежного дослідження.")
        for citation in (
            "Законопроєкт №15251 зареєстровано у травні.",
            "Законопроект номер 12345 винесено на розгляд.",
            "Ідентифікатор закупівлі — UA-2026-12-15-019534-a.",
        ):
            with self.subTest(citation=citation):
                self.assertNotIn('SOURCE', [x['dimension_en'] for x in
                    self.checker.analyze(citation + background)['missing_dimensions']])

    def test_untraceable_numbers_do_not_count_as_source(self):
        background = (" Міністерство розглядає питання регулювання, витрати і ризики "
                      "для громадян у різних адміністративних процедурах, а також "
                      "оцінює наслідки реалізації під час тривалого обговорення, "
                      "яке потребує подальшого порівняння та незалежного дослідження. "
                      "Представлено кілька загальних міркувань без деталей зовнішньої перевірки.")
        for citation in (
            "№15251.",
            "Законопроєкт обговорено.",
            "Ідентифікатор закупівлі — UA-2026-99-15-019534-a.",
            "UA-2026-12-15-019534-a.",
        ):
            with self.subTest(citation=citation):
                self.assertIn('SOURCE', [x['dimension_en'] for x in
                    self.checker.analyze(citation + background)['missing_dimensions']])

    def test_other_dimensions_and_advisory_status_are_unchanged(self):
        out = self.checker.analyze(
            "Міністерство завжди контролює цивільний транспорт у регіоні. "
            "У матеріалі наведено загальну характеристику перевезень без додаткових "
            "спостережень, вимірювань або пояснень для читача.")
        self.assertTrue(out['is_advisory_only'])
        self.assertEqual(
            [x['dimension_en'] for x in out['missing_dimensions']],
            ['CAUSATION', 'CONSEQUENCES', 'ALTERNATIVE POSITION'])


if __name__ == '__main__':
    unittest.main()

