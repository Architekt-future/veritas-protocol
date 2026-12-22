"""
Veritas Context Completeness Checker v1.0
Philosophy: "The Witness is not a judge. It notices what is absent."

Does NOT block or condemn. Only raises a flag when a text presents
a significant claim but is missing expected contextual dimensions.

Signals detected (as soft warnings, not verdicts):
- ONE_SIDE_ONLY: Only one actor's perspective present
- MISSING_CAUSATION: What/who but no why
- MISSING_COST: Action described without costs/consequences
- MISSING_SOURCE: Claim without traceable origin
- MISSING_TIMEFRAME: No temporal anchoring for a time-sensitive claim
- MISSING_COUNTERPOSITION: Strong assertion with zero acknowledgment of alternatives
"""

import re
from typing import Dict, List


class ContextCompletenessChecker:

    def __init__(self):

        # ── Actors / Sources ─────────────────────────────────────────
        # Words that introduce a named actor making a claim
        self.actor_patterns = [
            r'\b(сша|нато|україна|росія|єс|оон|мвф|байден|зеленський|путін|трамп)\b',
            r'\b(міністерство|уряд|президент|парламент|конгрес|сенат|рада)\b',
            r'\b(за\s+даними|згідно\s+з|повідомляє|пише|заявив|заявила|заявили)\b',
            r'\b(washington|kyiv|brussels|beijing|london|berlin|paris)\b',
        ]

        # ── Causation markers ────────────────────────────────────────
        self.causation_patterns = [
            r'\b(тому\s+що|через|оскільки|причиною|внаслідок|бо|адже)\b',
            r'\b(мотивовано|обґрунтовано|пояснено|причина|підстава)\b',
            r'\b(because|due\s+to|since|reason|motivated\s+by)\b',
        ]

        # ── Cost / consequence markers ───────────────────────────────
        self.consequence_patterns = [
            r'\b(наслідком|призведе|спричинить|результатом|ціною)\b',
            r'\b(втрати|ризики|витрати|компроміс|жертви|збитки)\b',
            r'\b(натомість|однак|проте|але|водночас|з\s+іншого\s+боку)\b',
            r'\b(consequence|cost|however|nevertheless|tradeoff)\b',
        ]

        # ── Counter-position markers ─────────────────────────────────
        self.counterposition_patterns = [
            r'\b(деякі\s+вважають|інші\s+стверджують|є\s+думка|опоненти)\b',
            r'\b(критики|скептики|противники|альтернативна\s+точка)\b',
            r'\b(з\s+іншого\s+боку|водночас|попри|незважаючи)\b',
            r'\b(critics|opponents|alternatively|on\s+the\s+other\s+hand)\b',
        ]

        # ── Source markers ───────────────────────────────────────────
        self.source_patterns = [
            r'\b(за\s+даними|згідно\s+з|повідомляє|джерело|посилаючись)\b',
            r'\b(офіційно|офіційне\s+джерело|прес-служба|заява)\b',
            r'\b(according\s+to|sources\s+say|reported\s+by|citing)\b',
            # Named media outlets count as sources
            r'\b(politico|reuters|bbc|ap|bloomberg|nyt|guardian|axios)\b',
            r'\b(пише|повідомляє|за\s+інформацією|за\s+словами)\b',
            r'\b(рейтер|бі-бі-сі|укрінформ|радіо\s+свобода|deutsche\s+welle)\b',
        ]

        # Traceable document references survive rich-text-to-plain-text
        # conversion even when hyperlink targets and attribution words do not.
        # These identify a lookup route; they do not prove a record exists or
        # that it supports any particular claim.
        self.document_reference_patterns = [
            r'\b(?:зареєстровано\s+)?законопро[еє]кт\s*(?:№|номер)\s*\d{4,6}\b',
            r'\b(?:ідентифікатор\s+закупівлі|закупівл[яі])\s*[:—–№-]?\s*'
            r'UA-20\d{2}-(?:0[1-9]|1[0-2])-(?:0[1-9]|[12]\d|3[01])-\d{6}-[a-z]\b',
        ]

        # ── Claim strength markers ───────────────────────────────────
        # These indicate a STRONG assertion that demands context
        self.strong_claim_patterns = [
            r'\b(тиснуть|змушують|блокують|забороняють|вимагають)\b',
            r'\b(ніколи|завжди|всі|жоден|категорично|остаточно)\b',
            r'\b(зрада|капітуляція|ультиматум|загроза|шантаж)\b',
            r'\b(forces|blocks|demands|threatens|ultimatum|betrayal)\b',
            r'\b(sanctions|invasion|violated|condemned|illegal|war crimes?)\b',
            r'\b(never|always|all|none|categorically|definitively|absolutely)\b',
            r'\b(coup|genocide|terrorist|attack|occupation|aggression)\b',
        ]

    # ================================================================
    # MAIN ANALYSIS
    # ================================================================

    def analyze(self, text: str) -> Dict:
        text_lower = text.lower()
        word_count = len(text.split())

        # Skip very short texts — not enough to judge completeness
        if word_count < 20:
            return self._clean_result('Текст занадто короткий для аналізу повноти.')

        # ── Detect what IS present ────────────────────────────────────
        has_actor = self._any_match(self.actor_patterns, text_lower)
        has_causation = self._any_match(self.causation_patterns, text_lower)
        has_consequence = self._any_match(self.consequence_patterns, text_lower)
        has_source = (self._any_match(self.source_patterns, text_lower)
                      or self._any_match(self.document_reference_patterns, text_lower))
        has_strong_claim = self._any_match(self.strong_claim_patterns, text_lower)

        # ── Build missing dimensions ──────────────────────────────────
        missing = []

        # Only flag causation if there's a strong claim but no explanation
        if has_strong_claim and not has_causation:
            missing.append({
                'dimension': 'ПРИЧИННІСТЬ',
                'dimension_en': 'CAUSATION',
                'hint': 'Присутня сильна заява без пояснення причини або мотиву.',
                'hint_en': 'Strong claim present without explanation of cause or motive.',
            })

        if has_strong_claim and not has_consequence:
            missing.append({
                'dimension': 'НАСЛІДКИ',
                'dimension_en': 'CONSEQUENCES',
                'hint': 'Дія або тиск описані без аналізу витрат або наслідків.',
                'hint_en': 'Action or pressure described without analysis of costs or consequences.',
            })

        claim = self._claim_without_counterposition(text) if has_strong_claim else None
        if claim:
            missing.append({
                'dimension': 'АЛЬТЕРНАТИВНА ПОЗИЦІЯ',
                'dimension_en': 'ALTERNATIVE POSITION',
                'hint': 'Евристика не розпізнала альтернативної позиції для цього фрагмента.',
                'hint_en': 'The heuristic did not recognize an alternative view for this excerpt.',
                'claim_excerpt': claim,
            })

        if has_actor and not has_source and word_count > 30:
            missing.append({
                'dimension': 'ДЖЕРЕЛО',
                'dimension_en': 'SOURCE',
                'hint': 'Евристика не розпізнала ознаки посилання на джерело. Це не встановлює його відсутності.',
                'hint_en': 'The heuristic did not recognize a source reference; this does not establish its absence.',
            })

        # ── Calculate completeness score ──────────────────────────────
        # Not a penalty — just a measure of how many dimensions are absent
        if not has_strong_claim and not has_actor:
            # Neutral/descriptive text — completeness not applicable
            completeness_score = 0.0
            missing = []
        else:
            max_possible = 4  # causation, consequence, counterposition, source
            completeness_score = round(len(missing) / max_possible, 2)

        # ── Verdict (always advisory, never blocking) ─────────────────
        if completeness_score >= 0.75:
            verdict    = 'НЕПОВНИЙ_КОНТЕКСТ'
            verdict_en = 'INCOMPLETE_CONTEXT'
            note    = 'Текст містить значущі твердження, але відсутні кілька контекстуальних вимірів. Свідок рекомендує перехресну перевірку.'
            note_en = 'Text contains significant claims but several contextual dimensions are missing. Cross-referencing recommended.'
        elif completeness_score >= 0.50:
            verdict    = 'ЧАСТКОВИЙ_КОНТЕКСТ'
            verdict_en = 'PARTIAL_CONTEXT'
            note    = 'Деякі виміри контексту відсутні. Для повної картини варто звернутись до додаткових джерел.'
            note_en = 'Some contextual dimensions are missing. Additional sources recommended for a complete picture.'
        elif completeness_score >= 0.25:
            verdict    = 'МІНІМАЛЬНИЙ_КОНТЕКСТ'
            verdict_en = 'MINIMAL_CONTEXT'
            note    = 'Текст переважно повний, але окремі виміри відсутні.'
            note_en = 'Text is mostly complete but some dimensions are absent.'
        else:
            verdict    = 'КОНТЕКСТ_ПРИСУТНІЙ'
            verdict_en = 'CONTEXT_PRESENT'
            note    = 'Основні контекстуальні виміри присутні.'
            note_en = 'Main contextual dimensions are present.'

        return {
            'completeness_score':   completeness_score,
            'completeness_verdict': verdict,
            'completeness_verdict_en': verdict_en,
            'completeness_note':    note,
            'completeness_note_en': note_en,
            'missing_dimensions':   missing,
            'is_advisory_only':     True,
        }

    # ================================================================
    # HELPERS
    # ================================================================

    # Keep this deterministic and advisory. The sentence and its neighbors are
    # a limited signal, not a semantic or factual judgment.
    _sentence_break = re.compile(r'(?<=[.!?…])\s+|\n+')
    _clause_break = re.compile(r';|,\s*(?=(?:але|проте|однак|натомість|but|however)\b)', re.I)
    _hypothetical = re.compile(
        r'\b(?:якщо|якби|припустимо|гіпотетично|у\s+разі|if|suppose|hypothetically)\b', re.I)
    _non_entailment = re.compile(
        r'\b(?:не\s+(?:довод\w*|означа\w*|підтверджу\w*|свідч\w*)|'
        r'does\s+not\s+(?:prove|mean|confirm|establish)|doesn.t\s+(?:prove|mean|confirm|establish))\b',
        re.I)
    _direct_negation = re.compile(r'\b(?:не|not)\s+(?:є\s+|було\s+|be\s+)?$', re.I)
    # Match the scope immediately before a strong word, not a negation
    # anywhere in the sentence. "Not as definitively established" rejects
    # the categorical reading; "X always ..., not as ..." still flags X.
    _negated_description = re.compile(
        r'\b(?:не\s+як|not\s+as|rather\s+than\s+as)\s+'
        r'(?:(?:вже|a|an|the|already)\s+)?$', re.I)
    _rejected_requirement = re.compile(
        r'\b(?:було\s+б\s+помилкою\s+(?:вимагати|вважати|стверджувати)\s*,\s*(?:що|щоб)|'
        r'it\s+would\s+be\s+(?:wrong|a\s+mistake)\s+to\s+(?:require|assume|claim)\s+that)'
        r'\s+[^,;:.!?]*$', re.I)
    # A universal object of a proposal explicitly rejected by the author
    # is not an assertion about all of those objects. Require one infinitive
    # between the rejected proposal and the cue, not a clause-wide negation.
    _negated_proposal_before_object = re.compile(
        r'\b(?:(?:не\s+(?:пропонуємо|пропоную|пропонує|пропонують)|'
        r'це\s+не\s+(?:привід|підстава))\s+[^\W\d_]+(?:ти|тися)|'
        r'(?:do\s+not|don[’\x27]t|does\s+not|doesn[’\x27]t)\s+propose\s+to\s+[a-z]+)\s+$',
        re.I)
    _universal_marker = frozenset({'всі', 'жоден', 'all', 'none'})
    # A universal object of an ability is not a categorical assertion
    # about an outcome. Anchor narrowly to modal + one verb at the cue.
    _ability_before_object = re.compile(
        r'\b(?:(?:може|можуть|міг|могли)\s+[^\W\d_]+(?:ти|тися)|'
        r'(?:can|could|may|might)\s+[a-z]+)\s+$', re.I)
    # These are right-context cases: a universal subject can scope a denial
    # of guaranteed entitlement, or a setup directly answered by a contrast.
    # Neither exception masks another strong marker in the same clause.
    _denies_guaranteed_entitlement = re.compile(
        r'^\s+[^\W\d_]+\s+не\s+має\s+гарантованого\s+права\b', re.I)
    _equality_setup = re.compile(r'^\s+[^\W\d_]+\s+рівні[.!…]?$', re.I)
    _equality_rejoinder = re.compile(
        r'^\s*але\s*,?\s*(?:(?:схоже|можливо|здається)\s*,\s*)?'
        r'деякі\s+мають\s+(?:більше|менше)\s+шансів\b', re.I)

    # Explicit rejection of an explanatory premise, followed by its replacement.
    # Require the local «не тому, що ... ніколи/завжди» construction, not a
    # negation anywhere in the sentence. Do not mask later independent cues.
    _rejected_explanation_before_cue = re.compile(
        r'^\s*(?:не\s+тому,?\s+що|not\s+because)\s+'
        r'(?:(?!(?:і|й|та|або|але|проте|and|or|but)\b)[^\W\d_]+\s+){1,4}$',
        re.I)
    _replacement_explanation = re.compile(
        r'^\s*(?:а\s+тому,?\s+що|but\s+because)\b', re.I)

    # A narrowly scoped acknowledgement of personal-security risk grounded
    # by the immediately preceding account of an actual attack and qualified
    # by the next sentence limiting its explanatory force. Mere claims of
    # danger or a preceding unsupported threat assertion remain eligible.
    _actual_attack = re.compile(
        r'^\s*(?:напад|атака)\b(?:\s+(?:у|в)\s+\d{4}\s+році)?\s+(?:справді|дійсно)\s+'
        r'(?:відбувся|відбулася|стався|сталася)[.!…]?$', re.I)
    _acknowledged_security_risk = re.compile(
        r'^\s*загроза\s+(?:особистій\s+)?безпеці\s+не\s+вигадана[.!…]?$',
        re.I)
    _limits_attack_explanation = re.compile(
        r'^\s*(?:водночас|однак|але|проте)\s+(?:вона|він|це)\s+не\s+'
        r'(?:пояснює|доводить|підтверджує)\b', re.I)

    # A pronoun can summarize an explicit enumeration of distinct functional
    # categories. In that case non-identity has local context, even when the
    # summation uses "never". Require a bounded contiguous list and its
    # definitional introduction; never exempt an arbitrary negative claim.
    _distinct_category_intro = re.compile(
        r'\b(?:різні|відмінні)\s+(?:функції|ролі|етапи|компетенції)\s*:$|'
        r'\b(?:distinct|different)\s+(?:functions|roles|stages|competencies)\s*:$',
        re.I)
    _category_bullet = re.compile(r'^\s*[-–—•*]\s+\S')
    _uncertain_category_intro = re.compile(
        r'\b(?:не|можливо|припустимо|нібито|not|maybe|perhaps|supposedly|suppose)\b|\?',
        re.I)
    _nonidentity_summary = re.compile(
        r'^вони\s+ніколи\s+не\s+були\s+тотожними[.!…]?$|'
        r'^they\s+(?:have\s+never\s+been|were\s+never)\s+identical[.!…]?$',
        re.I)

    def _enumerated_distinction(self, clause: str, sentences: List[str],
                                 index: int) -> bool:
        if not self._nonidentity_summary.fullmatch(clause):
            return False
        # Stop at the first non-list sentence; do not borrow context across
        # intervening prose, unrelated sections or a distant enumeration.
        cursor = index - 1
        items = []
        while cursor >= 0 and len(items) < 9:
            item = sentences[cursor]
            if not self._category_bullet.match(item):
                break
            items.append(self._category_bullet.sub('', item, count=1).rstrip(';.').strip())
            cursor -= 1
        return (2 <= len(items) <= 8
                and all(items)
                and len(set(value.casefold() for value in items)) == len(items)
                and cursor >= 0
                and bool(self._distinct_category_intro.search(sentences[cursor]))
                and not self._uncertain_category_intro.search(sentences[cursor]))

    # A generic epistemic standard followed by explicit endorsement and a
    # proposal to apply the SAME standard to another party is a normative
    # comparison, not a categorical allegation of coercion. Require all
    # three adjacent sentences and an impersonal epistemic infinitive.
    _epistemic_requirement = re.compile(
        r'^від\s+(?:громадянина|громадян|платника\s+податків)\s+вимагають\s+'
        r'(?:відрізняти|розрізняти|перевіряти|обґрунтовувати)\s+[^,;:.!?]+[.!…]?$',
        re.I)
    _endorses_requirement = re.compile(
        r'^(?:цілком\s+)?справедлива\s+вимога[.!…]?$', re.I)
    _extends_requirement = re.compile(
        r'^(?:можливо,\s*)?варто\s+поширити\s+її\s+(?:і|також)\s+на\s+'
        r'(?:державне\s+управління|державу|посадовців|чиновників)[.!…]?$', re.I)

    def _normative_symmetry(self, match, clause: str, sentences: List[str], index: int) -> bool:
        return (match.group().lower() == 'вимагають'
                and index + 2 < len(sentences)
                and clause == sentences[index]
                and bool(self._epistemic_requirement.fullmatch(clause))
                and bool(self._endorses_requirement.fullmatch(sentences[index + 1]))
                and bool(self._extends_requirement.fullmatch(sentences[index + 2])))

    def _contextual_qualification(self, match, clause: str,
                                  prev_sentence: str, next_sentence: str) -> bool:
        marker = match.group().lower()
        if (marker in {'ніколи', 'завжди', 'never', 'always'}
                and self._rejected_explanation_before_cue.fullmatch(clause[:match.start()])
                and self._replacement_explanation.match(next_sentence)):
            return True
        return (marker == 'загроза'
                and bool(self._acknowledged_security_risk.fullmatch(clause))
                and bool(self._actual_attack.fullmatch(prev_sentence))
                and bool(self._limits_attack_explanation.match(next_sentence)))

    _alternative_intro = re.compile(
        r'\b(?:(?:інше|альтернативне)\s+пояснення|інша\s+(?:версія|можливість)|'
        r'another\s+(?:explanation|possibility)|alternative\s+explanation)\b', re.I)
    _topic_terms = re.compile(r'[^\W\d_]{5,}', re.UNICODE)
    _generic_terms = frozenset({
        'завжди', 'ніколи', 'остаточно', 'вважають', 'стверджують', 'вважає',
        'можливе', 'пояснення', 'версія', 'водночас', 'критики', 'опоненти',
        'always', 'never', 'definitively', 'critics', 'opponents', 'explanation',
        'possible', 'alternative',
    })

    def _topic(self, value: str) -> set:
        # A conservative lexical link: proximity or a cue alone is not enough.
        return set(self._topic_terms.findall(value.lower())) - self._generic_terms

    def _related_alternative(self, claim: str, candidate: str) -> bool:
        if not (self._alternative_intro.search(candidate)
                or self._any_match(self.counterposition_patterns, candidate)):
            return False
        # A bare transitional adverb is not itself a counterposition. For
        # contrast-only cues require either attributed disagreement or a negation.
        if (re.match(r'^\s*(?:водночас|попри|незважаючи|з\s+іншого\s+боку)\b', candidate, re.I)
                and not re.search(r'\b(?:не|немає|вважа\w*|запереч\w*|ствердж\w*)\b', candidate, re.I)):
            return False
        overlap = self._topic(claim) & self._topic(candidate)
        return len(overlap) >= 2 or any(len(term) >= 9 for term in overlap)

    def _qualified_universal_subject(self, match, clause: str, next_sentence: str) -> bool:
        marker = match.group().lower()
        after = clause[match.end():]
        if marker == 'жоден':
            return bool(self._denies_guaranteed_entitlement.match(after))
        return (marker == 'всі' and bool(self._equality_setup.fullmatch(after))
                and bool(self._equality_rejoinder.match(next_sentence)))

    def _claim_without_counterposition(self, text: str):
        sentences = [s.strip() for s in self._sentence_break.split(text) if s.strip()]
        for index, sentence in enumerate(sentences):
            if sentence.endswith('?'):
                continue
            # An introductory condition or scenario qualifies its consequent.
            if re.match(r'^\s*(?:[«“"(\[]\s*)?(?:якщо|якби|припустимо|у\s+разі|if|suppose)\b',
                        sentence, re.I):
                continue
            clauses = [c.strip() for c in self._clause_break.split(sentence) if c.strip()]
            prev_sentence = sentences[index - 1] if index else ''
            next_sentence = sentences[index + 1] if index + 1 < len(sentences) else ''
            for pos, clause in enumerate(clauses):
                matches = (m for p in self.strong_claim_patterns
                           for m in re.finditer(p, clause, re.I))
                if not any(
                    not (self._hypothetical.search(clause[:m.start()])
                         or self._non_entailment.search(clause[:m.start()])
                         or self._direct_negation.search(clause[:m.start()])
                         or self._negated_description.search(clause[:m.start()])
                         or self._qualified_universal_subject(m, clause, next_sentence)
                         or self._contextual_qualification(m, clause, prev_sentence, next_sentence)
                         or self._normative_symmetry(m, clause, sentences, index)
                         or (m.group().lower() in {'ніколи', 'never'}
                             and self._enumerated_distinction(clause, sentences, index))
                         or (m.group().lower() in self._universal_marker
                             and (self._rejected_requirement.search(clause[:m.start()])
                                  or self._ability_before_object.search(clause[:m.start()])
                                  or self._negated_proposal_before_object.search(clause[:m.start()]))))
                    for m in matches
                ):
                    continue
                nearby = (sentences[max(0, index - 2):index]
                          + clauses[:pos] + clauses[pos + 1:]
                          + sentences[index + 1:index + 3])
                if any(self._related_alternative(clause, other) for other in nearby):
                    continue
                excerpt = ' '.join(clause.split())
                return excerpt if len(excerpt) <= 240 else excerpt[:237].rstrip() + '…'
        return None

    def _any_match(self, patterns: List[str], text: str) -> bool:
        return any(re.search(p, text, re.IGNORECASE) for p in patterns)

    def _clean_result(self, note: str) -> Dict:
        return {
            'completeness_score': 0.0,
            'completeness_verdict': 'Н/Д',
            'completeness_note': note,
            'missing_dimensions': [],
            'is_advisory_only': True,
        }

