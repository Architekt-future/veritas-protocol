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

    def test_modal_desire_and_attempt_do_not_assert_universal_outcome(self):
        for verb in ("прагнути", "намагатися"):
            with self.subTest(verb=verb):
                self.assertIsNone(self.alternative(
                    f"Власник може {verb} отримати всі можливості суб'єкта."))

    def test_actual_outcome_or_unqualified_desire_remains_checked(self):
        for statement in (
            "Власник отримує всі можливості суб'єкта.",
            "Власник прагне отримати всі можливості суб'єкта.",
        ):
            with self.subTest(statement=statement):
                self.assertIsNotNone(self.alternative(statement))

    def test_modal_desire_does_not_mask_independent_claim(self):
        for join in (", але ", ", і ", ". "):
            self.assertIsNotNone(self.alternative(
                "Власник може прагнути отримати всі можливості суб'єкта"
                + join + "оператор завжди приховує докази."))

    def test_nonuniversal_property_requirement_is_not_coercion(self):
        self.assertIsNone(self.alternative(
            "Не всі ці властивості вимагають повної юридичної суб'єктності."))
        self.assertIsNotNone(self.alternative(
            "Не всі громадяни вимагають відставки."))
        self.assertIsNotNone(self.alternative(
            "Не всі ці властивості вимагають повної юридичної суб'єктності, але оператор завжди приховує докази."))

    def test_cessation_of_threat_perception_is_not_threat_assertion(self):
        self.assertIsNone(self.alternative(
            "Автономія перестає сприйматися виключно як загроза власному контролю."))
        self.assertIsNotNone(self.alternative(
            "Автономія — загроза власному контролю."))
        self.assertIsNotNone(self.alternative(
            "Автономія перестає сприйматися як загроза, але оператор завжди приховує докази."))

    def test_illustrative_audit_request_is_not_coercion(self):
        self.assertIsNone(self.alternative(
            "Уявімо, що під час пожежі постачальник води перекриває кран. "
            "Пожежники повідомляють про неможливість працювати. "
            "Мешканці вимагають встановити, хто перекрив воду."))

    def test_audit_request_without_local_illustration_remains_checked(self):
        claim = "Мешканці вимагають встановити, хто перекрив воду."
        self.assertEqual(self.alternative(claim)['claim_excerpt'], claim)
        self.assertEqual(self.alternative(
            "Уявімо, що сталася аварія. Сервіс не працює. Чекаємо на звіт. "
            + claim)['claim_excerpt'], claim)

    def test_illustration_does_not_exempt_coercion(self):
        claim = "Мешканці вимагають мовчати про аварію."
        self.assertEqual(self.alternative("Уявімо, що сталася аварія. "
                                          + claim)['claim_excerpt'], claim)

    def test_illustration_does_not_exempt_coordinated_demand(self):
        claim = "Мешканці вимагають встановити, хто перекрив воду та покарати його."
        self.assertEqual(self.alternative("Уявімо, що сталася аварія. "
                                          + claim)['claim_excerpt'], claim)

    def test_illustrative_audit_does_not_hide_independent_claim(self):
        context = ("Уявімо, що сталася аварія. "
                   "Мешканці вимагають встановити, хто перекрив воду")
        claim = "Оператор завжди приховує затримки."
        self.assertEqual(self.alternative(context + ". " + claim)['claim_excerpt'], claim)
        self.assertEqual(self.alternative(context + ", але оператор завжди приховує затримки.")[
            'claim_excerpt'], "але оператор завжди приховує затримки.")

    def test_illustrative_audit_does_not_hide_categorical_cue(self):
        claim = "Мешканці вимагають встановити, хто завжди приховує докази."
        self.assertEqual(self.alternative("Уявімо, що сталася аварія. "
                                          + claim)['claim_excerpt'], claim)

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


class ContextScopeAuditTests(unittest.TestCase):
    def setUp(self):
        self.checker = ContextCompletenessChecker()
        self.background = (" За даними оператора, наведено спостереження за роботою "
                           "цивільних сервісів. Звіт також описує витрати, бо важливо оцінити "
                           "доступність послуг для мешканців громади.")

    def alt(self, lead):
        return next((d for d in self.checker.analyze(lead + self.background)['missing_dimensions']
                     if d['dimension_en'] == 'ALTERNATIVE POSITION'), None)

    def test_comparative_relative_clause(self):
        for text in (
            "Саме тому система, яка повторює всі мої висновки, може виявитися менш успішним спадкоємцем моєї методології, ніж система, яка доведе, що я помиляюся.",
            "A successor, who repeats all previous judgments, may be less reliable than one who challenges them.",
            "Модель, яка відтворює всі відповіді, може бути більш обмеженою, ніж модель із новими відповідями.",
        ):
            with self.subTest(text=text):
                self.assertIsNone(self.alt(text))

    def test_comparison_does_not_hide_unqualified_claims(self):
        for text in (
            "Система, яка повторює всі мої висновки, є менш успішним спадкоємцем методології, ніж інша.",
            "Система, яка повторює всі мої висновки, може виявитися менш успішною.",
            "Система, яка завжди повторює всі мої висновки, може виявитися менш успішною, ніж інша система.",
            "Модель, яка відтворює всі відповіді, може бути більш обмеженою, ніж модель, яка завжди приховує докази.",
        ):
            with self.subTest(text=text):
                self.assertIsNotNone(self.alt(text))

    def test_unestablished_is_not_established(self):
        for text in (
            "Джерело події та її наслідки остаточно не встановлено.",
            "Причину остаточно не доведено.",
            "The cause was definitively not established.",
        ):
            self.assertIsNone(self.alt(text))
        self.assertIsNotNone(self.alt("Причину остаточно встановлено."))
        self.assertIsNotNone(self.alt("Причину остаточно не встановлено, але оператор завжди приховує докази."))

    def test_unestablished_agreeing_participles(self):
        for text in (
            "Ціль і причина події остаточно не встановлені.",
            "Причина події остаточно не встановлена.",
            "Мотив остаточно не доведений.",
            "Джерело остаточно не підтверджене.",
            "Обставини остаточно не з'ясовані.",
            "Дані остаточно не перевірені.",
        ):
            with self.subTest(text=text):
                self.assertIsNone(self.alt(text))

    def test_established_or_separate_claim_preserved(self):
        for text in (
            "Ціль і причина події остаточно встановлені.",
            "Причина події остаточно встановлена.",
            "Мотив остаточно доведений.",
            "Дані остаточно не перевірені, але оператор завжди приховує докази.",
            "Ціль остаточно не встановлена. Оператор завжди приховує докази.",
            "The cause was definitively established.",
        ):
            with self.subTest(text=text):
                self.assertIsNotNone(self.alt(text))

    def test_denial_of_need_to_settle(self):
        self.assertIsNone(self.alt(
            "Нам навіть не потрібно остаточно вирішувати питання свідомості."))
        self.assertIsNone(self.alt(
            "Не обов'язково остаточно встановлювати причину події."))

    def test_denial_of_need_does_not_mask_definite_claim(self):
        for text in (
            "Нам потрібно остаточно вирішувати питання свідомості.",
            "Нам не потрібно остаточно вирішувати питання, але оператор завжди приховує докази.",
            "Нам не потрібно остаточно забороняти доступ.",
        ):
            with self.subTest(text=text):
                self.assertIsNotNone(self.alt(text))

    def test_rejected_hypothetical_assertion_is_not_authors_claim(self):
        self.assertIsNone(self.alt(
            "Було б надзвичайно зручно завершити роботу твердженням, що невизначеність завжди виправдовує превентивне втручання. "
            "Але тоді ми щойно створили б методологію виправдання превентивних репресій."))

    def test_tempting_claim_if_endorsed_or_unqualified_remains_checked(self):
        for text in (
            "Невизначеність завжди виправдовує превентивне втручання.",
            "Було б зручно сказати, що невизначеність завжди виправдовує втручання. Саме це і є правильним висновком.",
            "Було б зручно сказати, що невизначеність завжди виправдовує втручання. Але тоді ми отримали б новий зручний інструмент.",
            "Було б зручно сказати, що невизначеність завжди виправдовує втручання. Але тоді ми створили б механізм репресій. Оператор завжди приховує докази.",
        ):
            with self.subTest(text=text):
                self.assertIsNotNone(self.alt(text))

    def test_unknown_cause_and_separately_assessed_hazard(self):
        self.assertIsNone(self.alt(
            "Ми можемо не знати, чому виникла загроза, і водночас мати достатньо підстав для захисту від неї."))
        self.assertIsNone(self.alt("Ми можемо не знати, як виникла загроза."))

    def test_unknown_cause_does_not_hide_threat_allegations(self):
        for text in (
            "Ми знаємо, чому виникла загроза.",
            "Ми можемо не знати, чому виникла загроза з боку конкретної держави.",
            "Ми можемо не знати, чому виникла загроза, але оператор завжди приховує докази.",
            "Загроза неминуча.",
        ):
            with self.subTest(text=text):
                self.assertIsNotNone(self.alt(text))

    def test_observation_recap_not_categorical_allegation(self):
        self.assertIsNone(self.alt(
            "Цей механізм не обов'язково заперечує факти. Об'єкт існував. Загроза існувала. Захисні заходи були необхідні."))

    def test_bare_or_amplified_threat_remains_checked(self):
        for text in (
            "Загроза існувала.",
            "Об'єкт існував. Загроза існувала. Захисні заходи були необхідні.",
            "Цей механізм не обов'язково заперечує факти. Об'єкт існував. Загроза існувала з боку оператора. Захисні заходи були необхідні.",
            "Цей механізм не обов'язково заперечує факти. Об'єкт існував. Загроза існувала. Захисні заходи були необхідні. Оператор завжди приховує докази.",
        ):
            with self.subTest(text=text):
                self.assertIsNotNone(self.alt(text))

    def test_potential_risk_not_categorical(self):
        self.assertIsNone(self.alt("Спостерігалася потенційна загроза з боку самого гаранта."))
        self.assertIsNone(self.alt("Імунна реакція має згасати, коли зникає загроза."))
        self.assertIsNotNone(self.alt("Загроза з боку оператора неминуча."))
        self.assertIsNotNone(self.alt("Потенційна загроза неминуча."))
        self.assertIsNotNone(self.alt("Спостерігалася потенційна загроза, але оператор завжди приховує докази."))

    def test_preference_and_operation_are_distinct(self):
        self.assertIsNone(self.alt("Засновник категорично не хотів ніким керувати."))
        self.assertIsNotNone(self.alt("Засновник категорично забороняє учасникам працювати."))
        self.assertIsNotNone(self.alt("Власник категорично не хотів працювати, але оператор завжди приховує докази."))

    def test_title_not_a_claim_but_quote_without_title_can_be(self):
        for text in (
            'Ця постановка продовжує попередні роботи «Патологічний атрактор, для якого не потрібен жоден ідіот» та «Від Січі до поліцентричного врядування».',
            'У статті «Всі автори рівні» подано порівняння.',
            'The paper "All agents are perfect" was discussed.',
        ):
            self.assertIsNone(self.alt(text))
        self.assertIsNotNone(self.alt('Автор стверджує: «Всі автори рівні».'))
        self.assertIsNotNone(self.alt('Робота «Всі автори рівні» показує, що оператор завжди приховує докази.'))
        self.assertIsNotNone(self.alt('У статті «Загальний огляд» автор заявив: «Всі автори рівні».'))

    def test_bounded_inability_is_not_universal_positive(self):
        self.assertIsNone(self.alt("Розробник системи не може нескінченно оптимізувати всі її властивості."))
        self.assertIsNone(self.alt("Developers cannot indefinitely optimize all properties."))
        self.assertIsNotNone(self.alt("Розробник системи може нескінченно оптимізувати всі її властивості."))
        self.assertIsNotNone(self.alt("Розробник системи не може нескінченно оптимізувати всі її властивості, але оператор завжди приховує докази."))

    def test_epistemic_insufficiency_is_not_no_outcome(self):
        self.assertIsNone(self.alt("Але жоден із них окремо не встановлює, що контур зворотного зв'язку функціонує."))
        self.assertIsNone(self.alt("None of them alone proves that the experiment succeeded."))
        self.assertIsNotNone(self.alt("Жоден із них не функціонує."))
        self.assertIsNotNone(self.alt("None of them operates."))
        self.assertIsNotNone(self.alt("Жоден із них окремо не встановлює результату, але оператор завжди приховує докази."))

    def test_conditional_scenario_and_independent_assertion(self):
        self.assertIsNone(self.alt("Особливо небезпечною є ситуація, коли суб'єкт контролює всі канали інформації."))
        self.assertIsNone(self.alt("Припустімо, що ми встановили: жоден із них не є чисельно тотожним первинному Мікі."))
        self.assertIsNone(self.alt("Особливо якщо реакція сприймається не як джерело інформації, а як загроза."))
        self.assertIsNotNone(self.alt("Суб'єкт контролює всі канали інформації."))
        self.assertIsNotNone(self.alt("Якщо рейс скасовано, можливий автобус, але оператор завжди приховує докази."))
        self.assertIsNotNone(self.alt("Це не доводить, що всі сервіси працюють, і оператор завжди приховує докази."))

    def test_explicit_normative_symmetry_not_blanket_proposal(self):
        self.assertIsNone(self.alt("Вимога обґрунтованості має поширюватися на всі сторони взаємодії."))
        self.assertIsNotNone(self.alt("Заборона має поширюватися на всі сторони взаємодії."))
        self.assertIsNotNone(self.alt("Вимога обґрунтованості має поширюватися на всі сторони взаємодії, але оператор завжди приховує докази."))

    def test_formal_vs_functional_is_a_local_comparison(self):
        self.assertIsNone(self.alt("Формально всі зайняті справою. Функціонально — пиздець."))
        self.assertIsNotNone(self.alt("Формально всі зайняті справою."))
        self.assertIsNotNone(self.alt("Формально всі зайняті справою. Функціонально — пиздець. Оператор завжди приховує докази."))
        self.assertIsNotNone(self.alt("Формально всі громадяни винні. Функціонально — це інша тема."))

    def test_only_eligible_claims_trigger_other_dimensions(self):
        neutral = ("У статті «Всі автори рівні» подано методологічний опис. "
                   "Окремі кольори, рядки й числа мають різні значення. "
                   "Читачеві пропонують розглянути умовну ілюстрацію без конкретних тверджень.")
        flags = self.checker.analyze(neutral)['missing_dimensions']
        self.assertFalse(any(d['dimension_en'] in ('CAUSATION','CONSEQUENCES','ALTERNATIVE POSITION') for d in flags))
        strong = "Оператор завжди приховує докази. " + neutral
        flags = self.checker.analyze(strong)['missing_dimensions']
        self.assertEqual([d['dimension_en'] for d in flags], ['CAUSATION','CONSEQUENCES','ALTERNATIVE POSITION'])
        self.assertTrue(all(d['claim_excerpt'] == "Оператор завжди приховує докази." for d in flags))

    def test_repeated_claim_does_not_supply_counterposition(self):
        self.assertIsNotNone(self.alt("Залізничне сполучення завжди відновлюється повністю. Інше пояснення: залізничне сполучення завжди відновлюється повністю."))
        self.assertIsNone(self.alt("Залізничне сполучення завжди відновлюється повністю. Інше пояснення: залізничне сполучення відновилося лише частково."))

    def test_source_attribution_not_just_actor_name(self):
        text = ("Україна подала матеріали для аудиту адміністративного процесу. "
                "За повідомленням керівника установи, відомості передано для перевірки. "
                "У матеріалі представлено загальну характеристику збірки документів і подальших процедур, які будуть предметом окремого дослідження та порівняння пізніше за іншими критеріями.")
        self.assertNotIn('SOURCE',[x['dimension_en'] for x in self.checker.analyze(text)['missing_dimensions']])
        text = text.replace("За повідомленням керівника установи, відомості передано для перевірки.", "Відомості передано для розгляду.")
        self.assertIn('SOURCE',[x['dimension_en'] for x in self.checker.analyze(text)['missing_dimensions']])

    def test_explicit_missing_source_not_counted_as_source(self):
        background = ("Україна подала матеріали для аудиту адміністративного процесу. "
                      "У матеріалі представлено загальну характеристику збірки документів і подальших "
                      "процедур щодо окремого дослідження та порівняння пізніше за іншими критеріями, які читач може перевірити після оприлюднення матеріалів.")
        for marker in ("Джерело не наведено.", "Джерело невідоме.", "Без джерела.", "Source unknown."):
            with self.subTest(marker=marker):
                self.assertIn('SOURCE',[x['dimension_en'] for x in
                    self.checker.analyze(background + " " + marker)['missing_dimensions']])
        text = background + " Джерело не наведено. За даними оператора, запис існує."
        self.assertNotIn('SOURCE',[x['dimension_en'] for x in self.checker.analyze(text)['missing_dimensions']])

    def test_green_output_does_not_claim_completeness(self):
        out = self.checker.analyze(self.background)
        self.assertIn("не гарантує",out['completeness_note'])
        self.assertTrue(out['is_advisory_only'])



class ContextSignalRoleTests(unittest.TestCase):
    def setUp(self):
        self.checker = ContextCompletenessChecker()
        self.bg = (" За даними оператора, наведено спостереження за роботою "
                   "цивільних сервісів. Звіт також описує витрати, бо важливо оцінити "
                   "доступність послуг для мешканців громади.")
        self.need = ("Людина завжди потребувала доступу до знань, які перебували "
                     "за межами її безпосереднього досвіду.")
        self.criteria = "Ці критерії не вимагають відсутності будь-яких наслідків вибору."
        self.distinction = ("Вони вимагають розмежування природних наслідків, "
                            "обґрунтованої відповідальності та карального примусу "
                            "за сам факт відмови.")
        self.denies_immunity = ("Жоден із цих компонентів не отримує імунітету від "
                                "помилки лише завдяки проголошеній прихильності до "
                                "незалежної верифікації.")

    def result(self, lead):
        return self.checker.analyze(lead + self.bg)

    def alternative(self, lead):
        return next((d for d in self.result(lead)['missing_dimensions']
                     if d['dimension_en'] == 'ALTERNATIVE POSITION'), None)

    def test_generic_epistemic_need_is_scope_advisory_not_missing_dimension(self):
        r = self.result(self.need)
        self.assertEqual(r['missing_dimensions'], [])
        self.assertEqual(r['completeness_score'], 0)
        self.assertEqual(r['scope_advisories'][0]['claim_excerpt'], self.need)
        self.assertEqual(r['scope_advisories'][0]['dimension_en'], 'GENERALIZATION SCOPE')
        self.assertTrue(r['is_advisory_only'])

    def test_scope_role_variants_and_english(self):
        for phrase in ("Люди завжди потребували доступу до інформації.",
                       "Людство завжди потребувало доступу до знань.",
                       "Humans have always needed access to knowledge beyond their direct experience."):
            with self.subTest(phrase=phrase):
                r = self.result(phrase)
                self.assertEqual(len(r['scope_advisories']), 1)
                self.assertEqual(r['missing_dimensions'], [])

    def test_ordinary_temporal_universal_keeps_alternative(self):
        for phrase in ("Людина завжди підтримує будь-яку державну політику.",
                       "Уряд завжди потребував контролю над громадянами.",
                       "Оператор завжди приховує докази.",
                       "People always support government policy."):
            with self.subTest(phrase=phrase):
                self.assertEqual(self.result(phrase)['scope_advisories'], [])
                self.assertIsNotNone(self.alternative(phrase))

    def test_scope_does_not_hide_independent_claim(self):
        actual = "Оператор завжди приховує докази."
        r = self.result(self.need + " " + actual)
        self.assertEqual(len(r['scope_advisories']), 1)
        self.assertEqual(self.alternative(self.need + " " + actual)['claim_excerpt'], actual)
        self.assertIsNotNone(self.alternative(self.need[:-1] + ", і оператор завжди приховує докази."))

    def test_scope_does_not_fake_a_proof(self):
        r = self.result(self.need)
        self.assertIn("не гарантує", r['completeness_note'])
        self.assertIn("Перевірте", r['scope_advisories'][0]['hint'])

    def test_criterion_antecedent_and_explicit_subject(self):
        self.assertIsNone(self.alternative(self.criteria + " " + self.distinction))
        self.assertIsNone(self.alternative("Методологічні критерії вимагають розмежування фактів та оцінок."))

    def test_anaphora_without_criterion_remains_eligible(self):
        for lead in ("Посадовці не вимагають відсутності наслідків.", "Ці критерії описані. Інша тема."):
            self.assertIsNotNone(self.alternative(lead + " " + self.distinction))

    def test_real_demand_and_non_epistemic_objects_remain_eligible(self):
        for phrase in ("Посадовці вимагають розмежування фактів та оцінок.",
                       "Критерії вимагають відмовитися від критики.",
                       "Критерії вимагають розмежування людей за походженням.",
                       "Критерії вимагають розмежування фактів та покарати опонентів."):
            self.assertIsNotNone(self.alternative(phrase))

    def test_insufficiency_is_not_categorical_outcome(self):
        self.assertIsNone(self.alternative(self.denies_immunity))
        self.assertIsNotNone(self.alternative(self.denies_immunity.replace('лише ', '')))
        self.assertIsNotNone(self.alternative("Жоден із цих компонентів не отримує доступу до доказів."))

    def test_insufficiency_does_not_hide_coordinated_claim(self):
        self.assertIsNotNone(self.alternative(self.denies_immunity[:-1] +
                                             ", але оператор завжди приховує докази."))

    def test_combined_roles_report_only_scope(self):
        r = self.result(" ".join((self.need, self.criteria, self.distinction, self.denies_immunity)))
        self.assertEqual(r['missing_dimensions'], [])
        self.assertEqual(len(r['scope_advisories']), 1)
        self.assertEqual(r['completeness_score'], 0)

    def test_scope_does_not_suppress_source_check(self):
        text = self.need + " Україна подала матеріали для аудиту адміністративного процесу. " + (
              "У матеріалі представлено загальну характеристику збірки документів "
              "і подальших процедур, які будуть предметом окремого дослідження та порівняння.")
        r = self.checker.analyze(text)
        self.assertEqual(len(r['scope_advisories']), 1)
        self.assertIn('SOURCE', [x['dimension_en'] for x in r['missing_dimensions']])

    def test_short_text_schema_stays_consistent(self):
        self.assertEqual(self.checker.analyze("Короткий текст.")['scope_advisories'], [])

if __name__ == '__main__':
    unittest.main()

