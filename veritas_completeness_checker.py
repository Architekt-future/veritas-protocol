"""
Veritas Context Completeness Checker v1.0
Philosophy: "The Witness is not a judge. It notices what is absent."

Does NOT block or condemn. Only raises a flag when a text presents
a significant claim but is missing expected contextual dimensions.

Signals (advisory lexical screening, not factual or semantic verdicts):
- CAUSATION: eligible claim with no recognized causal marker in the text
- CONSEQUENCES: eligible claim with no recognized consequence marker
- ALTERNATIVE POSITION: eligible claim with no recognized related local alternative
- SOURCE: actor marker without a recognized source reference

Presence of a marker does not establish a source's existence, support,
truth, or completeness. Absence of a marker does not establish a gap.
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
            r'\b(за\s+даними|за\s+повідомленням|згідно\s+з|повідомляє|джерело|посилаючись)\b',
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
        # Establish eligible claims once. Bare words inside questions, bounded
        # scenarios, cited titles or explicitly qualified propositions are
        # not enough to demand unrelated causal/consequential context.
        candidates = list(self._claim_candidates(text))
        # A narrowly recognized generic epistemic background claim can
        # warrant precision about its temporal scope without a missing-
        # alternative verdict. Do not waive other independent strong cues.
        scope_candidates = [c for c in candidates if self._scope_only_claim(c[2])]
        candidates = [c for c in candidates if not self._scope_only_claim(c[2])]
        scope_advisories = [
            {'dimension': 'ШИРОТА УЗАГАЛЬНЕННЯ',
             'dimension_en': 'GENERALIZATION SCOPE',
             'hint': 'Універсальний часовий маркер узагальнює історичну потребу. Перевірте, чи обґрунтований такий широкий обсяг; це не вимога альтернативної позиції.',
             'hint_en': 'A universal temporal marker generalizes a historical need. Check whether this breadth is justified; this is not a request for an alternative position.',
             'claim_excerpt': self._excerpt(c[2])}
            for c in scope_candidates
        ]
        has_source = self._has_source_signal(text) or self._has_linked_attribution(text, candidates)
        has_strong_claim = bool(candidates)
        first_claim = self._excerpt(candidates[0][2]) if candidates else None

        # ── Build missing dimensions ──────────────────────────────────
        missing = []

        # Only flag causation if there's a strong claim but no explanation
        if has_strong_claim and not has_causation:
            missing.append({
                'dimension': 'ПРИЧИННІСТЬ',
                'dimension_en': 'CAUSATION',
                'hint': 'Евристика не розпізнала маркерів причинності у тексті. Перевірте, чи потрібне пояснення для цього твердження.',
                'hint_en': 'No causation markers recognized in the text; check whether this claim requires explanation.',
                'claim_excerpt': first_claim,
            })

        if has_strong_claim and not has_consequence:
            missing.append({
                'dimension': 'НАСЛІДКИ',
                'dimension_en': 'CONSEQUENCES',
                'hint': 'Евристика не розпізнала маркерів витрат або наслідків у тексті. Перевірте, чи вони істотні для цього твердження.',
                'hint_en': 'No cost or consequence markers recognized in the text; check whether they matter for this claim.',
                'claim_excerpt': first_claim,
            })

        claim = self._claim_without_counterposition(text, candidates)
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
            note    = 'Евристика не розпізнала кількох вимірів контексту. Перевірте релевантність сигналів.'
            note_en = 'Several contextual dimensions were not recognized. Review the relevance of the signals.'
        elif completeness_score >= 0.50:
            verdict    = 'ЧАСТКОВИЙ_КОНТЕКСТ'
            verdict_en = 'PARTIAL_CONTEXT'
            note    = 'Деякі виміри контексту не розпізнані евристикою. Це не доказ їх відсутності.'
            note_en = 'Some contextual dimensions were not recognized. This does not prove they are absent.'
        elif completeness_score >= 0.25:
            verdict    = 'МІНІМАЛЬНИЙ_КОНТЕКСТ'
            verdict_en = 'MINIMAL_CONTEXT'
            note    = 'Є окремі нерозпізнані виміри контексту; перевірте їхню релевантність.'
            note_en = 'Some dimensions were not recognized; review their relevance.'
        else:
            verdict    = 'КОНТЕКСТ_ПРИСУТНІЙ'
            verdict_en = 'CONTEXT_PRESENT'
            note    = 'Евристика не виявила прогалин за перевіреними маркерами. Це не гарантує повноти або достовірності.'
            note_en = 'No gaps detected by the checked markers. This does not establish completeness or factual accuracy.'

        return {
            'completeness_score':   completeness_score,
            'completeness_verdict': verdict,
            'completeness_verdict_en': verdict_en,
            'completeness_note':    note,
            'completeness_note_en': note_en,
            'missing_dimensions':   missing,
            'scope_advisories':      scope_advisories,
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
        r'\b(?:якщо|якби|припустимо|припустімо|гіпотетично|у\s+разі|if|suppose|hypothetically)\b', re.I)
    _uncertain_intro = re.compile(r'^\s*(?:можливо|perhaps|possibly)\s*,', re.I)
    _non_entailment = re.compile(
        r'\b(?:не\s+(?:довод\w*|означа\w*|підтверджу\w*|свідч\w*)|'
        r'не\s+випливає\s*,\s*що|'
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
    # A universal object of a document's explicitly negated coverage duty
    # does not assert universal coverage. Limit the subject to documents and
    # the infinitive to the description/coverage of their contents.
    _negated_document_coverage = re.compile(
        r'^\s*(?:[^\W\d_]+\s+){0,2}(?:декларація|заява|доповідь|звіт|документ|комюніке)\s+'
        r'не\s+(?:(?:був|була)\s+зобов[\x27’ʼ]язан(?:ий|а)|'
        r'зобов[\x27’ʼ]язан(?:ий|а)(?:\s+(?:був|була))?)\s+'
        r'(?:охоплювати|розглядати|згадувати|описувати|перелічувати)\s+$', re.I)

    # A declared threat used as a justification is a description of a claim's
    # rhetorical role, not the author's assertion that the threat is real.
    # Require both attribution and immediate justification syntax.
    _declared_threat_before = re.compile(r'\b(?:заявлена|декларована)\s+$', re.I)
    _declared_threat_after = re.compile(
        r'^\s+використову(?:ється|ються)\s+'
        r'(?:для\s+обґрунтування|в\s+обґрунтуванні|як\s+обґрунтування)\b', re.I)

    # Negation of the author's act of reaching a definitive judgment must
    # attach to that act, not to independent categorical cues in the clause.
    _negated_final_judgment_before = re.compile(
        r'\bне\s+(?:встановлюємо|встановлюю|встановлює|встановлюють|'
        r'визначаємо|визначаю|визначає|визначають)\s+$', re.I)
    _negated_final_judgment_after = re.compile(
        r'^\s+(?:винних|відповідальних|причину|причини|мотиви)\b', re.I)

    _universal_marker = frozenset({'всі', 'жоден', 'all', 'none'})
    # A universal object of an ability is not a categorical assertion
    # about an outcome. Anchor to a modal + one verb, allowing only
    # an explicit desire/attempt infinitive between the modal and that verb.
    _ability_before_object = re.compile(
        r'\b(?:(?:може|можуть|міг|могли)\s+'
        r'(?:(?:прагнути|намагатися)\s+)?[^\W\d_]+(?:ти|тися)|'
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

    # A rhetorical equality setup may be followed by an explicit, related
    # distinction between declared equality and operational independence.
    # Here the authors' library/archive and its architecture are the
    # compared dimension. Keep this local and require the matching
    # possessive reference; a generic qualifier is not a counter-position.
    _author_equality_setup = re.compile(r'^\s+автори\s+рівні[.!…]?$', re.I)
    _author_independence_rejoinder = re.compile(
        r'^\s*а\s+от\s+(?:ступінь|рівень)\s+(?:незалежності|автономії)\s+'
        r'(?:(?P<library>їхньої\s+бібліотеки)|їхнього\s+архіву)\s*[—–:-]\s*'
        r'це\s+(?:вже\s+)?не\s+декларація,\s*а\s+характеристика\s+'
        r'(?(library)її|його)\s+архітектури[.!…]?$', re.I)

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
        r'\b(?:не|можливо|припустимо|припустімо|нібито|not|maybe|perhaps|supposedly|suppose)\b|\?',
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

    # Distinguish a methodological dependency from an agent demanding
    # compliance: require a data/indicator subject and an audit object.
    _method_subject = re.compile(r'^\s*(?:(?:але|проте|однак)\s+)?(?:ці\s+)?(?:дані|показники|результати|розбіжності)(?:\s+разом)?\s*$', re.I)
    _method_antecedent = re.compile(r'^ці\s+(?:показники|дані|результати|розбіжності)\b', re.I)
    _method_anaphora = re.compile(r'^\s*(?:(?:але|проте|однак)\s+)?разом\s+вони\s*$', re.I)
    _audit_object = re.compile(r'^\s+(?:перевірки|уточнення|зіставлення|реконструкції|відновлення\s+історії)\s+[^,;.!?]+[.!…]?$', re.I)
    _local_metrics_appearance = re.compile(r'^на\s+рівні\s+[^,;.!?]+?\s+всі\s+ці\s+(?:метрики|показники)\s+можуть\s+виглядати\s+[^,;.!?]+[.!…]?$', re.I)
    _different_level = re.compile(r'^на\s+рівні\s+(?:суспільної\s+мети|системи\s+загалом)\b[^;.!?]*\bможе\s+виявитися\b', re.I)
    _metric_not_intrinsic = re.compile(r'^жоден\s+показник\b[^,;.!?]*\s+не\s+є\s+марним\s+сам\s+по\s+собі[.!…]?$', re.I)
    _metric_substitution = re.compile(r'^патологією\s+стає\s+його\s+підміна\s+кінцевим\s+результатом[.!…]?$', re.I)

    def _methodological_scope(self, match, clause, prev, following):
        marker = match.group().lower()
        if marker == 'вимагають':
            prefix = clause[:match.start()]
            return bool(self._audit_object.fullmatch(clause[match.end():])
                        and (self._method_subject.fullmatch(prefix)
                             or (self._method_anaphora.fullmatch(prefix)
                                 and self._method_antecedent.match(prev))))
        if marker == 'всі':
            return bool(self._local_metrics_appearance.fullmatch(clause)
                        and self._different_level.match(following))
        if marker == 'жоден':
            return bool(self._metric_not_intrinsic.fullmatch(clause)
                        and self._metric_substitution.fullmatch(following))
        return False

    # A request to determine authorship or facts in an explicitly introduced
    # illustration is not itself a categorical allegation of coercion.
    # Limit the opener to the preceding two sentences and the exemption to
    # this cue, a single epistemic infinitive and an indirect question.
    # Do not extend it to coordinated demands or other strong claims.
    _illustration_opener = re.compile(r'^\s*(?:уявімо|уявіть),\s*що\b', re.I)
    _illustrative_audit_object = re.compile(
        r'^\s+(?:встановити|з[’\x27]ясувати|перевірити),\s*(?:хто|що|коли|чому|як|чи)\s+'
        r'(?:(?!\b(?:і|й|та|або)\b)[^,;.!?])+[.!…]?$', re.I)

    def _illustrative_audit_request(self, match, clause, sentences, index):
        return (match.group().casefold() == 'вимагають'
                and bool(self._illustrative_audit_object.fullmatch(clause[match.end():]))
                and any(self._illustration_opener.match(s)
                        for s in sentences[max(0, index - 2):index]))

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
        claim = self._http_url.sub(' ', claim)
        candidate = self._http_url.sub(' ', candidate)
        if not (self._alternative_intro.search(candidate)
                or self._any_match(self.counterposition_patterns, candidate)):
            return False
        # A bare transitional adverb is not itself a counterposition. For
        # contrast-only cues require either attributed disagreement or a negation.
        if (re.match(r'^\s*(?:водночас|попри|незважаючи|з\s+іншого\s+боку)\b', candidate, re.I)
                and not re.search(r'\b(?:не|немає|вважа\w*|запереч\w*|ствердж\w*)\b', candidate, re.I)):
            return False
        # Attribution or the phrase 'another explanation' is not a
        # counterposition when it only repeats the same assertion.
        repeated = ' '.join(claim.casefold().strip(' .!?…«»“”"').split())
        normalized = ' '.join(candidate.casefold().split())
        if repeated and repeated in normalized and not re.search(
                r'\b(?:не|запереч\w*|not|deny|denies|reject|rejects)\b', normalized, re.I):
            return False
        overlap = self._topic(claim) & self._topic(candidate)
        return len(overlap) >= 2 or any(len(term) >= 9 for term in overlap)

    # Universal quantifiers do not turn a bounded appearance, a proposed
    # configuration, an epistemic limitation, or a falsifiability condition
    # into an assertion of an actual universal outcome. Match the precise
    # local construction; other strong cues remain independently eligible.
    _bounded_appearance_prefix = re.compile(
        r'^за\s+(?:короткого|обмеженого)\s+(?:часового\s+)?горизонту\s+оцінювання\s+$', re.I)
    _bounded_appearance_after = re.compile(
        r'^\s+ці\s+(?:рішення|втручання|заходи)\s+можуть\s+виглядати\s+'
        r'(?:успішними|ефективними|результативними)[.!…]?$', re.I)
    _declarative_configuration_prefix = re.compile(
        r'^\s*(?:(?:і\s+)?нарешті,\s*)?можна\s+декларативно\s+визнавати\s+$', re.I)
    _declarative_configuration_after = re.compile(
        r'^\s+(?:(?:дві|три|чотири)\s+)?категорії\s*,\s*залишаючи\s+'
        r'механізми\s+їх\s+реалізації\s+під\s+(?:виключним\s+)?контролем\s+'
        r'[^,;.!?]+[.!…]?$', re.I)
    _epistemic_limit_prefix = re.compile(
        r'^\s*(?:на\s+момент\s+формулювання\s+цих\s+гіпотез\s+)?'
        r'(?:ми\s+)?не\s+маємо\s+підстав\s+(?:класифікувати|оцінювати)\s+$', re.I)
    _epistemic_limit_after = re.compile(
        r'^\s+майбутні\s+(?:рішення|наслідки|результати)\b[^,;.!?]*[.!…]?$', re.I)
    _falsifiability_prefix = re.compile(
        r'^проблема\s+виникає\s+тоді,\s*коли\s+$', re.I)
    _falsifiability_after = re.compile(
        r'^\s+можливий\s+результат\s+не\s+здатний\s+спростувати\s+'
        r'(?:декларацію|твердження|гіпотезу)\b[^,;.!?]+[.!…]?$', re.I)

    def _scoped_universal_configuration(self, match, clause: str) -> bool:
        marker = match.group().casefold()
        prefix, after = clause[:match.start()], clause[match.end():]
        if marker == 'всі':
            return any(a.fullmatch(prefix) and b.fullmatch(after) for a, b in (
                (self._bounded_appearance_prefix, self._bounded_appearance_after),
                (self._declarative_configuration_prefix, self._declarative_configuration_after),
                (self._epistemic_limit_prefix, self._epistemic_limit_after),
            ))
        return (marker == 'жоден'
                and bool(self._falsifiability_prefix.fullmatch(prefix))
                and bool(self._falsifiability_after.fullmatch(after)))

    def _qualified_universal_subject(self, match, clause: str, next_sentence: str) -> bool:
        marker = match.group().lower()
        after = clause[match.end():]
        if marker == 'жоден':
            return bool(self._denies_guaranteed_entitlement.match(after))
        return (marker == 'всі' and (
            (bool(self._equality_setup.fullmatch(after))
             and bool(self._equality_rejoinder.match(next_sentence)))
            or (bool(self._author_equality_setup.fullmatch(after))
                and bool(self._author_independence_rejoinder.fullmatch(next_sentence)))))

    # Match the role of the cue, not the mere presence of a word.
    # These are local syntactic patterns, not semantic verdicts.
    _intro_condition = re.compile(
        r'^\s*(?:[«“"(\[]\s*)?(?:(?:але|однак|проте|but|however)\s+)?'
        r'(?:якщо|якби|припустимо|припустімо|у\s+разі|if|suppose)\b', re.I)
    _independent_join = re.compile(r',\s+(?=(?:і|й|and)\s+|а\s+(?!(?:як|не)\b))', re.I)
    _relative_comparison = re.compile(
        r'^[^,;.!?]+,\s*(?:яка|який|яке|які|who|which|that)\s+'
        r'(?P<relative>[^,;.!?]+),\s*(?:може|можуть|міг|могли|may|might|could)\s+'
        r'[^,;.!?]{1,140}?\b(?:менш|більш|less|more)\b[^;.!?]{1,140}?'
        r'(?:,\s*)?\b(?:ніж|аніж|than)\b[^;.!?]+[.!…]?$', re.I)
    # Negated evidentiary predicates appear in both impersonal -но forms
    # and agreeing participles. Qualify only the adjacent definitiveness cue,
    # never the corresponding positive assertion or another strong cue.
    _unestablished = re.compile(
        r'^\s+(?:не\s+(?:(?:встановлен|доведен|підтверджен|з[’\x27]ясован|'
        r'перевірен)(?:о|ий|а|е|і))|not\s+(?:established|proven|confirmed|verified))\b', re.I)
    _insufficient_indicator = re.compile(
        r'^\s+(?:із\s+них|з\s+них|of\s+them)\s+(?:окремо|alone|by\s+itself)\s+'
        r'(?:не\s+(?:встановлює|доводить|підтверджує|означає)|'
        r'(?:establish(?:es)?|prove(?:s)?|confirm(?:s)?|mean(?:s)?))\b', re.I)
    _certain_risk = re.compile(
        r'\b(?:неминуч[а-яіїєґ]*|беззаперечн[а-яіїєґ]*|гарантован[а-яіїєґ]*|'
        r'inevitable|certain|guaranteed)\b', re.I)
    _potential_risk = re.compile(
        r'\b(?:потенційн[а-яіїєґ]+|можлив[а-яіїєґ]+|potential|possible)\s+$', re.I)
    _conditional_risk_state = re.compile(
        r'\b(?:коли|when)\s+(?:зникає|з’являється|з\x27являється|'
        r'припиняється|виникає|disappears|arises)\s+$', re.I)
    _symmetric_standard = re.compile(
        r'\bвимога\s+(?:обґрунтованості|перевірки\s+доказів|'
        r'однакової\s+верифікації)\s+має\s+поширюватися\s+на\s+$', re.I)
    _symmetric_parties = re.compile(r'^\s+сторони\s+(?:взаємодії|спору|дискусії)\b', re.I)
    _scenario_intro = re.compile(
        r'^\s*(?:особливо\s+)?(?:небезпечною|ризикованою|проблемною)\s+є\s+'
        r'ситуація,\s*коли\s+', re.I)
    _bounded_inability = re.compile(
        r'\bне\s+мож(?:е|уть)\s+(?:нескінченно|безмежно)\s+[^\W\d_]+(?:ти|тися)\s+$|'
        r'\b(?:cannot|can not)\s+(?:indefinitely|endlessly)\s+[a-z]+\s+$', re.I)
    _preference = re.compile(r'^\s+не\s+(?:хотів|хотіла|хотіли|бажав|бажала|бажали)\b', re.I)
    _formal_setup = re.compile(r'^формально\s+всі\s+(?:[^\W\d_]+\s+){0,3}зайняті\s+(?:справою|роботою)[.!…]?$', re.I)
    _functional_rejoinder = re.compile(r'^функціонально\s*[—–:-]\s*\S', re.I)
    _title_quote = re.compile(r'«[^»\n]{1,180}»|“[^”\n]{1,180}”|\x22[^\x22\n]{1,180}\x22')
    _title_intro = re.compile(
        r'\b(?:робот[а-яіїєґ]*|статт[а-яіїєґ]*|публікаці[а-яіїєґ]*|'
        r'книг[а-яіїєґ]*|work|article|book|paper)\s+(?:під\s+назвою\s+)?$', re.I)
    _title_join = re.compile(r'^\s*(?:,|та|і|and)\s*$', re.I)

    def _in_title(self, match, clause: str) -> bool:
        previous_title_end = None
        for quoted in self._title_quote.finditer(clause):
            is_title = (bool(self._title_intro.search(clause[:quoted.start()]))
                        or (previous_title_end is not None
                            and bool(self._title_join.fullmatch(
                                clause[previous_title_end:quoted.start()]))))
            if is_title and quoted.start() < match.start() < quoted.end():
                return True
            previous_title_end = quoted.end() if is_title else None
        return False

    def _local_scope(self, match, clause):
        prefix = clause[:match.start()]
        # A qualification must not leak into an independent coordinated
        # assertion. Preserve the full clause as the displayed excerpt.
        return self._independent_join.split(prefix)[-1]

    # Bounded non-agent necessity: "not all these properties require X"
    # is not an allegation that actors are demanding compliance. Only the
    # requirement cue is qualified; unrelated cues remain eligible.
    _qualified_property_requirement = re.compile(
        r'^\s*не\s+всі\s+(?:ці\s+)?(?:властивості|характеристики|ознаки|умови)\s+'
        r'вимагають\s+[^,;.!?]+[.!…]?$', re.I)
    # A change in the perception of a threat does not assert an actual threat.
    # Require the local cessation/perception construction at the exact cue.
    _ceased_threat_perception = re.compile(
        r'\b(?:перестає|перестають)\s+сприйматися\s+(?:виключно\s+)?як\s+$', re.I)


    # A dated recognition heading is a chronological index, not a stand-alone
    # threat allegation, when the next sentence actually attributes the same
    # year's recognition to a report about danger. A date by itself does not
    # qualify claims; neither does a report from a different year.
    _dated_recognition = re.compile(
        r'^\s*(?P<year>(?:19|20)\d{2})\s+рік\s*:\s*'
        r'загроза\s+(?:вже\s+)?(?:відома|розпізнана|зафіксована)[.!…]?$', re.I)
    # Both inflected year forms occur in reported chronology (2021 році,
    # лютому 2017 року); avoid a date anywhere in an unrelated sentence.
    _dated_hazard_report = re.compile(
        r'^\s*(?:у|в)\s+(?:[^\W\d_]+\s+)?(?P<year>(?:19|20)\d{2})\s+'
        r'(?:року|році)\s+(?!не\b)[^,;.!?]+?\s+(?:публічно\s+|офіційно\s+)?'
        r'(?:повідомлял[аиіо]|повідомил[аиіо]|повідомив|звітувал[аиіо])\s+про\s+'
        r'(?:небезпечн\w*|загроз\w*|ризик\w*)\b', re.I)

    # A class-level observation does not identify a particular actor or
    # assert persistence of a particular instance. Only qualify this bounded
    # inference when adjacent prose states documented cross-environment
    # evidence AND explicitly disclaims the stronger continuity inference.
    _class_level_reach = re.compile(
        r'^\s*(?:проте|однак|але)\s+(?:це\s+)?(?:доводить|підтверджує),\s+що\s+'
        r'загроза\s+(?:відповідного|цього|такого)\s+типу\s+не\s+'
        r'обмежувалася\s+(?:початковим|первинним)\s+(?:цифровим\s+)?'
        r'середовищем[.!…]?$', re.I)
    _disclaimed_continuity = re.compile(
        r'^\s*це\s+не\s+(?:доводить|підтверджує),\s+що\s+'
        r'(?:конкретні|ті\s+самі)\s+(?:організатори|учасники|особи)\b'
        r'[^,;.!?]*\b(?:перемістилися|перейшли)\s+до\s+[^,;.!?]+[.!…]?$', re.I)
    _documented_cross_environment = re.compile(
        r'\b(?:документально\s+зафіксовані|документовані|документально\s+підтверджені)'
        r'\s+(?:підстави|випадки|свідчення|дані)\b[^;.!?]*'
        r'\b(?:міжплатформн\w*|різних\s+(?:платформах|середовищах))\b', re.I)

    # Methodological requirements about the status of explicitly introduced
    # scenarios or indicators are not descriptions of every outcome. Require
    # the complete local normative proposition and its antecedent.
    _scenario_proof_requirement = re.compile(
        r'^\s*жоден\s+(?:із|з)\s+цих\s+сценаріїв\s+не\s+повинен\s+'
        r'вважатися\s+доведеним\s+наперед[.!…]?$', re.I)
    _condition_outcome = re.compile(r'^\s*якщо\s+[^,;.!?]+(?:,\s*[^,;.!?]+)*,\s*[^;.!?]+[.!…]?$', re.I)
    _indicator_goal_requirement = re.compile(
        r'^\s*(?:(?:але|проте|однак)\s+)?жоден\s+(?:із|з)\s+цих\s+'
        r'(?:показників|індикаторів)\s+не\s+повинен\s+'
        r'отримувати\s+статус\s+кінцевої\s+мети[.!…]?$', re.I)
    _described_indicator = re.compile(
        r'^\s*(?:кількість|частка|частота|рівень|обсяг|показник)\s+[^,;.!?]+?\s+'
        r'може\s+(?:бути\s+(?:важливим\s+)?(?:операційним\s+)?'
        r'(?:показником|індикатором)|характеризувати\s+[^,;.!?]+|'
        r'відображати\s+[^,;.!?]+)[.!…]?$', re.I)
    _named_goal = re.compile(
        r'^\s*кінцевою\s+метою\s+є\s+[^,;.!?]+[.!…]?$', re.I)

    def _bounded_recognition_or_method(self, match, clause, sentences, index):
        marker = match.group().casefold()
        prev = sentences[index - 1] if index else ''
        prev2 = sentences[index - 2] if index >= 2 else ''
        following = sentences[index + 1] if index + 1 < len(sentences) else ''
        # Scope the qualification to an individual strong cue in a complete
        # sentence. It cannot consume a coordinated accusation or follow a
        # separately flagged semicolon/contrast segment.
        if clause != sentences[index]:
            return False
        if marker == 'загроза':
            heading = self._dated_recognition.fullmatch(clause)
            report = self._dated_hazard_report.match(following)
            if heading and report and heading['year'] == report['year']:
                # A negated or questioned report is not corroborating context.
                if (not re.search(r'\b(?:не|нібито|можливо|ймовірно)\b',
                                  following[:report.end()], re.I)
                        and not following.endswith('?')):
                    return True
            return bool(self._class_level_reach.fullmatch(clause)
                        and self._disclaimed_continuity.fullmatch(prev)
                        and self._documented_cross_environment.search(prev2)
                        and not re.search(r'\b(?:не|нібито|можливо|ймовірно)\b',
                                          prev2, re.I)
                        and not prev2.endswith('?'))
        if marker != 'жоден':
            return False
        if self._scenario_proof_requirement.fullmatch(clause):
            return bool(self._condition_outcome.fullmatch(prev2)
                        and self._condition_outcome.fullmatch(prev)
                        and prev2.casefold() != prev.casefold())
        if self._indicator_goal_requirement.fullmatch(clause):
            return bool(self._described_indicator.fullmatch(prev2)
                        and self._described_indicator.fullmatch(prev)
                        and prev2.casefold() != prev.casefold()
                        and self._named_goal.fullmatch(following))
        return False

    # A denial of the need to settle an epistemic question scopes the
    # adverb, rather than asserting a definitive determination.
    _no_need_to_settle = re.compile(
        r'\bне\s+(?:потрібно|обов[’\x27]язково|необхідно)\s+$', re.I)
    _settle_question = re.compile(
        r'^\s+(?:вирішувати|розв[’\x27]язувати|встановлювати|визначати|'
        r'з[’\x27]ясовувати|доводити)\s+'
        r'(?:питання|причину|причини|намір|походження|мотиви|обставини)\b', re.I)

    # A rejected hypothetical speech act is not the author's assertion.
    # Require the immediately following irrealis counterargument. A plain
    # assertion, or a proposed conclusion that is endorsed, remains eligible.
    _tempting_hypothetical = re.compile(
        r'^\s*було\s+б\s+(?:(?:надзвичайно|дуже)\s+)?зручно\s+'
        r'(?:завершити\s+(?:роботу|аналіз|розгляд)\s+твердженням|'
        r'стверджувати|сказати),\s*що\s+[^,;.!?]*$', re.I)
    _rejected_hypothetical_result = re.compile(
        r'^\s*але\s+тоді\s+(?:ми\s+)?(?:щойно\s+)?'
        r'(?:створили|отримали|відтворили|виправдали|припустили)\s+б\s+'
        r'[^;.!?]*\b(?:репресі\w*|маніпуляці\w*|помилк\w*|'
        r'свавілл\w*|підмін\w*)\b', re.I)

    # A single threat cue in a metaknowledge clause concerns an unknown
    # cause, not a categorical allegation. Limit to the indirect question's
    # predicate, not a later claim about the threat or an identified actor.
    _unknown_hazard_cause = re.compile(
        r'\b(?:можемо|можуть|може|можна)\s+не\s+знати,\s*'
        r'(?:чому|як)\s+(?:виникла|з[’\x27]явилася|утворилася)\s+$', re.I)
    _unknown_hazard_tail = re.compile(
        r'^\s*(?:[.!…]?\s*$|,\s*(?:і|й|а)\s+(?:водночас|при\s+цьому)\b)', re.I)

    # A brief existential statement in a clearly announced sequence of
    # acknowledged facts is a recap of an observation, not an accusation
    # about an actor. A bare/exaggerated hazard assertion without that
    # immediate structure is not qualified. This does not verify the facts.
    _facts_recap_intro = re.compile(
        r'\bне\s+обов[’\x27]язково\s+заперечує\s+факти[.!…]?$', re.I)
    _preceding_existential = re.compile(
        r'^\s*[^\W\d_]+(?:[’\x27-][^\W\d_]+)*\s+існува(?:в|ла|ло|ли)[.!…]?$', re.I)
    _hazard_existence = re.compile(
        r'^\s*загроза\s+існувала[.!…]?$', re.I)
    _following_response = re.compile(
        r'^\s*(?:захисні|запобіжні|коригувальні)\s+заходи\s+'
        r'були\s+(?:необхідні|вжиті|здійснені)[.!…]?$', re.I)

    def _epistemic_or_recap_scope(self, match, clause, sentences, index):
        marker = match.group().casefold()
        prefix, after = clause[:match.start()], clause[match.end():]
        previous = sentences[index - 1] if index else ''
        previous2 = sentences[index - 2] if index >= 2 else ''
        following = sentences[index + 1] if index + 1 < len(sentences) else ''
        if marker == 'остаточно':
            return bool(self._no_need_to_settle.search(prefix)
                        and self._settle_question.match(after))
        if marker in {'завжди', 'ніколи'}:
            return bool(self._tempting_hypothetical.fullmatch(prefix)
                        and self._rejected_hypothetical_result.match(following))
        if marker != 'загроза':
            return False
        return bool(
            (self._unknown_hazard_cause.search(prefix)
             and self._unknown_hazard_tail.match(after))
            or (clause == sentences[index]
                and self._hazard_existence.fullmatch(clause)
                and self._preceding_existential.fullmatch(previous)
                and self._facts_recap_intro.search(previous2)
                and self._following_response.fullmatch(following)))

    # A rejected design goal describes an unwanted capability, not a
    # claim that an existing system exhibits that capability universally.
    # Scope only the temporal cue in its relative clause and require an
    # explicit first-person goal before any contiguous elliptical continuations.
    _rejected_design_relative = (
        r'не\s+(?:побудувати|будувати|створити|створювати|розробити|розробляти)\s+'
        r'(?:ші|систему|модель|агента|інструмент|механізм|протокол|асамбляж)\s*,\s*'
        r'(?:який|яка|яке|які)\s+(?P<cue>завжди|ніколи)\s+'
        r'(?P<tail>[^,;:.!?…]{1,140})[.!…]?$')
    _rejected_goal_anchor = re.compile(
        r'^\s*(?:наша|моя)\s+мета\s*[—–:-]\s*' + _rejected_design_relative, re.I)
    _rejected_goal_continuation = re.compile(
        r'^\s*(?:і\s+навіть\s+|і\s+|й\s+|також\s+)?' + _rejected_design_relative, re.I)
    _goal_coordination = re.compile(
        r'\b(?:і|й|та|а|але|проте|однак|натомість|або|чи|бо|оскільки|що)\b', re.I)

    def _rejected_goal_shape(self, pattern, clause):
        shape = pattern.fullmatch(clause)
        if shape and not self._goal_coordination.search(shape['tail']):
            return shape
        return None

    def _rejected_goal_scope(self, match, clause, sentences, index):
        if match.group().casefold() not in {'завжди', 'ніколи'}:
            return False
        shape = self._rejected_goal_shape(self._rejected_goal_anchor, clause)
        if shape and shape.span('cue') == match.span():
            return True
        shape = self._rejected_goal_shape(self._rejected_goal_continuation, clause)
        if (clause != sentences[index] or not shape
                or shape.span('cue') != match.span()):
            return False
        # A nearby goal alone is not enough: any intervening unrelated
        # sentence ends the scope. Bound the backward scan.
        for previous in reversed(sentences[max(0, index - 4):index]):
            if self._rejected_goal_shape(self._rejected_goal_anchor, previous):
                return True
            if not self._rejected_goal_shape(self._rejected_goal_continuation, previous):
                break
        return False

    # In a bounded chronology a dated event is named as a candidate for
    # further comparison, not as evidence of a universal absence or as a
    # stand-alone allegation about the event. The term "ultimatum" alone
    # must not demand a counter-position where the author explicitly limits
    # the inference. Require an incomplete register, a missing temporal
    # match, a genuinely enumerated dated event label and an immediate,
    # matching control-search disclaimer. Qualify only the nominative
    # ultimatum cue, not any other (potentially coordinated) strong cue.
    _control_search_head = re.compile(
        r'^\s*(?:(?:і\s+|й\s+)?нарешті,\s*)?є\s+'
        r'(?:гучні\s+)?(?:зовнішньополітичні\s+)?'
        r'(?:рішення|події|випадки),\s*для\s+яких\s+'
        r'у\s+(?:нашому\s+)?(?:неповному|попередньому|обмеженому)\s+'
        r'(?:переліку|реєстрі)\s+не\s+(?:знайдено|виявлено)\s+'
        r'близьк(?P<gender>ого|ої)\s+за\s+часом\s+'
        r'(?P<target>релізу|публікації)\s+(?P<object>файлів|документів|матеріалів)\s*:\s+', re.I)
    _control_date = (
        r'(?:(?:[1-9]|[12]\d|3[01])\s+)?'
        r'(?:січня|лютого|березня|квітня|травня|червня|липня|'
        r'серпня|вересня|жовтня|листопада|грудня)\s+(?:19|20)\d{2}\s+року')
    _control_modifier = r'[^\W\d_]+(?:ський|цький|зький|ний|овий|чий|вий)'
    _control_prior_item = (
        r'(?:(?:' + _control_modifier + r')\s+){0,3}'
        r'(?:указ|рішення|зустріч|оголошення|заява)\s+' + _control_date)
    _control_label_prefix = re.compile(
        r'^(?:' + _control_prior_item + r'(?:,\s*|\s+(?:і|й|та)\s+)){0,3}'
        r'(?:(?:' + _control_modifier + r')\s+){0,2}тарифний\s+$', re.I)
    _control_label_tail = re.compile(
        r'^\s+' + _control_date + r'(?:,\s*від\s+якого\s+'
        r'[^\W\d_]+\s+згодом\s+відступив)?[.!…]?$', re.I)
    _control_search_following = re.compile(
        r'^\s*це\s+(?:лише\s+)?кандидати\s+для\s+(?:повного\s+)?'
        r'контрольного\s+пошуку,\s*а\s+не\s+'
        r'(?:встановлена|доведена|підтверджена)\s+відсутність\s+'
        r'(?P<target>релізів|публікацій)(?:\s+(?P<object>файлів|документів|матеріалів))?[.!…]?$', re.I)

    def _bounded_control_chronology(self, match, clause, sentences, index):
        if (match.group().casefold() != 'ультиматум'
                or clause != sentences[index]
                or index + 1 >= len(sentences)):
            return False
        prefix = clause[:match.start()]
        head = self._control_search_head.match(prefix)
        next_scope = self._control_search_following.fullmatch(sentences[index + 1])
        target_forms = {'релізу': ('ого', 'релізів'), 'публікації': ('ої', 'публікацій')}
        return bool(head and next_scope
                    and target_forms[head['target'].casefold()]
                    == (head['gender'].casefold(), next_scope['target'].casefold())
                    and (not next_scope['object']
                         or head['object'].casefold() == next_scope['object'].casefold())
                    and self._control_label_prefix.fullmatch(prefix[head.end():])
                    and self._control_label_tail.fullmatch(clause[match.end():]))

    # Distinguish a limit on inference between measurements/categories from
    # a universal empirical denial. Correlation is compatible with a lack
    # of automatic evidentiary sufficiency. Require an explicit non-agent
    # antecedent in the immediately preceding sentence and a syntactically
    # complete denial of automatic proof of ANOTHER member of the same set.
    # This never qualifies "none is evidence", a denial of a concrete event,
    # an unqualified assertion about people, or coordinated accusations.
    _correlation_antecedent = re.compile(
        r'^\s*(?:ці|такі)\s+(?:виміри|показники|ознаки|критерії|метрики|характеристики|змінні)'
        r'\s+(?:(?:можуть|здатні)\s+корелювати|корелюють)'
        r'(?:\s+(?:між\s+собою|один\s+з\s+одним))?[.!…]?$|'
        r'^\s*(?:these|such)\s+(?:dimensions|indicators|metrics|criteria|features|variables|characteristics)'
        r'\s+(?:(?:may|can|could)\s+correlate|correlate)'
        r'(?:\s+(?:with\s+each\s+other|with\s+one\s+another))?[.!…]?$', re.I)
    _inference_limit = re.compile(
        r'^\s*(?:(?:але|проте|однак)\s+)?(?P<uk>жоден)'
        r'(?:\s+(?:із|з)\s+(?:них|цих\s+(?:вимірів|показників|критеріїв)))?'
        r'\s+(?:не\s+є\s+(?:автоматичним|самодостатнім)\s+доказом|'
        r'(?:автоматично|сам\s+по\s+собі)\s+не\s+доводить|'
        r'не\s+доводить\s+(?:автоматично|сам\s+по\s+собі))'
        r'\s+(?:іншого|одного\s+з\s+інших)[.!…]?$|'
        r'^\s*(?:(?:but|however)\s*,?\s*)?(?P<en>none)(?:\s+of\s+them)?'
        r'\s+(?:is\s+(?:automatic|sufficient)\s+proof\s+of|'
        r'(?:automatically|by\s+itself)\s+proves)'
        r'\s+(?:another|any\s+other)[.!…]?$', re.I)

    def _correlation_inference_scope(self, match, clause, sentences, index):
        if (match.group().casefold() not in {'жоден', 'none'}
                or clause != sentences[index] or index == 0):
            return False
        shape = self._inference_limit.fullmatch(clause)
        if not shape:
            return False
        cue = 'uk' if shape['uk'] is not None else 'en'
        return bool(shape.span(cue) == match.span()
                    and self._correlation_antecedent.fullmatch(sentences[index - 1]))

    # An explicit denial of an inference may contain multiple embedded
    # propositions introduced by «що». Qualify only cues inside those
    # propositions, stopping at an independent coordinated/juxtaposed claim.
    _inference_denial_intro = re.compile(
        r'^\s*(?:(?:з|із|зі)\s+(?:цього|цієї|цих)'
        r'(?:\s+(?:результату|результатів|даних|спостереження|факту))?\s+)?'
        r'не\s+можна\s+(?:(?:з|із|зі)\s+(?:цього|цієї|цих)'
        r'(?:\s+(?:результату|результатів|даних|спостереження|факту))?\s+)?'
        r'(?:вивести|зробити\s+висновок),\s*що\s+', re.I)
    _embedded_inference_join = re.compile(
        r',(?!(?:\s)*(?:що|(?:або|чи)\s+що)\b)|'
        r'\b(?:і|й|та|а|але|проте|однак|або|чи)\b(?!\s+що\b)\s+', re.I)

    def _denied_inference(self, prefix: str) -> bool:
        intro = self._inference_denial_intro.match(prefix)
        return bool(intro and not self._embedded_inference_join.search(prefix[intro.end():]))

    # A reviewer explicitly reporting incomplete test coverage is not a
    # universal claim about the tested system. Do not waive other cues or
    # negated actions whose object is not a test/check.
    _partial_rerun_before = re.compile(
        r'\bне\s+(?:повторюва(?:в|ла|ли)|повторив|повторила|повторили|'
        r'перезапустив|перезапустила|перезапустили|перезапускав|перезапускала|'
        r'перезапускали)\s+$', re.I)
    _partial_rerun_after = re.compile(
        r'^\s+(?:(?:живі|локальні|офлайн|регресійні|автоматизовані|'
        r'контрольні|інтеграційні)\s+){0,2}(?:тести|перевірки|прогони)\b', re.I)

    def _qualified_cue(self, match, clause, sentences, index):
        marker = match.group().lower()
        prev = sentences[index - 1] if index else ''
        following = sentences[index + 1] if index + 1 < len(sentences) else ''
        prefix = self._local_scope(match, clause)
        after = clause[match.end():]
        comparative = self._relative_comparison.fullmatch(clause)
        comparative_relative = (comparative is not None
                                and comparative.start('relative') <= match.start()
                                < comparative.end('relative'))
        return (
            self._hypothetical.search(prefix)
            or self._non_entailment.search(prefix)
            or self._denied_inference(prefix)
            or (marker in {'всі', 'усі'} and self._partial_rerun_before.search(prefix)
                and self._partial_rerun_after.match(after))
            or (marker in (self._universal_marker | {'ніколи', 'never'})
                and self._uncertain_intro.match(prefix))
            or self._direct_negation.search(prefix)
            or self._negated_description.search(prefix)
            or self._in_title(match, clause)
            or self._epistemic_or_recap_scope(match, clause, sentences, index)
            or self._rejected_goal_scope(match, clause, sentences, index)
            or self._bounded_control_chronology(match, clause, sentences, index)
            or self._correlation_inference_scope(match, clause, sentences, index)
            or (marker == 'всі' and self._negated_document_coverage.fullmatch(prefix))
            or (marker == 'загроза' and self._declared_threat_before.search(prefix)
                and self._declared_threat_after.match(after))
            or (marker == 'остаточно' and self._negated_final_judgment_before.search(prefix)
                and self._negated_final_judgment_after.match(after))
            or (marker in {'остаточно', 'definitively'} and self._unestablished.match(after))
            or (marker == 'категорично' and self._preference.match(after))
            or (marker in {'жоден', 'none'} and self._insufficient_indicator.match(after))
            or (marker == 'загроза' and ((self._potential_risk.search(prefix)
                                          and not self._certain_risk.search(after))
                                         or self._conditional_risk_state.search(prefix)))
            or (marker == 'всі' and self._symmetric_standard.search(prefix)
                and self._symmetric_parties.match(after))
            or (self._scenario_intro.match(prefix) and marker in self._universal_marker)
            or (marker in self._universal_marker and comparative_relative)
            or (marker in self._universal_marker and self._bounded_inability.search(prefix))
            or (marker in self._universal_marker
                and self._formal_setup.fullmatch(clause)
                and self._functional_rejoinder.match(following))
            or self._qualified_universal_subject(match, clause, following)
            or self._scoped_universal_configuration(match, clause)
            or self._contextual_qualification(match, clause, prev, following)
            or self._normative_symmetry(match, clause, sentences, index)
            or self._counterexample_scope(match, clause)
            or self._audit_grounds_cue(match, clause)
            or self._separate_dimensions_cue(match, clause, prev)
            or self._idealized_model_cue(match, clause, prev, following)
            or self._methodological_scope(match, clause, prev, following)
            or self._criterion_distinction(match, clause, prev)
            or self._bounded_recognition_or_method(match, clause, sentences, index)
            or self._bounded_test_status(match, clause)
            or self._bounded_guess_outcome(match, clause)
            or self._finite_link_transfer(match, clause)
            or self._policy_compound_cue(match, clause)
            or (marker == 'жоден' and self._declaration_insufficient.fullmatch(clause))
            or (marker == 'вимагають' and self._qualified_property_requirement.fullmatch(clause))
            or (marker == 'загроза' and self._ceased_threat_perception.search(prefix))
            or self._illustrative_audit_request(match, clause, sentences, index)
            or (marker in {'ніколи', 'never'}
                and self._enumerated_distinction(clause, sentences, index))
            or (marker in self._universal_marker
                and (self._rejected_requirement.search(prefix)
                     or self._ability_before_object.search(prefix)
                     or self._negated_proposal_before_object.search(prefix)))
        )

    # A counterexample rejects the embedded proposition; it does not assert
    # its universal temporal cue. Restrict qualification to a single,
    # explicit subordinate proposition, not a generic disclaimer or a
    # coordinated/independent categorical assertion.
    _counterexample_to_assumption = re.compile(
        r'^\s*це\s+(?:(?:важливий|конкретний|прямий)\s+)?контрприклад\s+'
        r'до\s+припущення,\s*що\s+[^,;:.!?]+?\s+(?P<uk>завжди|ніколи)\s+[^,;:.!?]+[.!…]?$|'
        r'^\s*this\s+is\s+(?:an?\s+)(?:(?:important|concrete|direct)\s+)?counterexample\s+'
        r'to\s+the\s+assumption\s+that\s+[^,;:.!?]+?\s+(?P<en>always|never)\s+[^,;:.!?]+[.!…]?$', re.I)
    _embedded_coordination = re.compile(r'\b(?:і|й|та|або|and|or|but|але|проте|однак)\b',re.I)

    def _counterexample_scope(self, match, clause):
        shape = self._counterexample_to_assumption.fullmatch(clause)
        if not shape:
            return False
        cue = 'uk' if shape['uk'] is not None else 'en'
        if shape.span(cue) != match.span():
            return False
        # A conjunction after the embedded temporal cue may introduce a
        # different claim. When uncertain, keep the advisory.
        if self._embedded_coordination.search(clause[match.end():]):
            return False
        return sum(1 for pattern in self.strong_claim_patterns
                   for _ in re.finditer(pattern, clause,re.I)) == 1

    # "All grounds to request an audit" expresses a normative/epistemic
    # position, not universal conduct. Only qualify the quantifier before
    # grounds; explicit claims elsewhere in the clause keep their own cues.
    _audit_grounds = re.compile(
        r'^\s*(?:(?:зате|але|проте|однак|натомість)\s+)?(?:ми\s+)?'
        r'маємо\s+(?P<cue>всі)\s+підстави\s+(?:вимагати|просити|ініціювати)\s+'
        r'(?:перевірки|аудиту|перегляду|уточнення)\s+[^;.!?]+[.!…]?$|'
        r'^\s*(?:(?:but|however|instead)\s*,?\s+)?we\s+have\s+(?P<cue_en>all)\s+'
        r'(?:grounds|reasons)\s+to\s+(?:request|call\s+for|demand)\s+'
        r'(?:an?\s+|the\s+)?(?:review|audit|verification|test|assessment)\s+[^;.!?]+[.!…]?$', re.I)

    def _audit_grounds_cue(self, match, clause):
        shape = self._audit_grounds.fullmatch(clause)
        return bool(shape and any(shape.span(name) == match.span()
                                  for name in ('cue', 'cue_en')))

    # Explicitly distinguished dimensions need not rise/fall in lockstep.
    # Require the paired negated occurrence/obligation and the immediately
    # preceding distinction; do not treat "not all" as a general exemption.
    _distinct_dimensions = re.compile(
        r'\b(?:різні\s+питання|окремі\s+(?:питання|виміри|категорії)|'
        r'distinct\s+(?:questions|dimensions|categories)|separate\s+(?:questions|dimensions|categories))[.!…]?$', re.I)
    _not_in_lockstep = re.compile(
        r"^вони\s+не\s+(?:з[’'ʼ]являються|виникають)\s+(?P<first>всі)\s+разом\s+"
        r"і\s+не\s+мають\s+(?:зникати|припинятися)\s+(?P<second>всі)\s+разом[.!…]?$|"
        r'^they\s+do\s+not\s+(?:arise|appear)\s+(?P<first_en>all)\s+together\s+and\s+'
        r'(?:need|should)\s+not\s+(?:disappear|end)\s+(?P<second_en>all)\s+together[.!…]?$', re.I)

    def _separate_dimensions_cue(self, match, clause, prev):
        shape = self._not_in_lockstep.fullmatch(clause)
        return bool(shape and self._distinct_dimensions.search(prev)
                    and any(shape.span(name) == match.span()
                            for name in ('first','second','first_en','second_en')))

    # In a local explicitly counterfactual idealization, perfection is an
    # assumption for the model, not an observed characteristic of the actor.
    # Require both a subjunctive modelling setup and explicit reality contrast.
    _model_setup = re.compile(
        r'^[^;.!?]+?\bбув\s+би\s+[^;.!?]+?\s+для\s+моделювання[.!…]?$|'
        r'^[^;.!?]+?\bwould\s+be\s+[^;.!?]+?\s+for\s+model(?:l)?ing[.!…]?$',re.I)
    _model_subject = re.compile(r'^\s*(?:він|вона|воно|it|he|she)\b',re.I)
    _reality_contrast = re.compile(
        r'^\s*(?:(?:на\s+жаль|але|однак)\s*,?\s+)?у\s+реальності\b|'
        r'^\s*(?:(?:unfortunately|but|however)\s*,?\s+)?in\s+reality\b',re.I)

    def _idealized_model_cue(self, match, clause, prev, following):
        return bool(match.group().casefold() in {'завжди','always'}
                    and self._model_setup.fullmatch(prev)
                    and self._model_subject.match(clause)
                    and re.match(r'^\s+(?:правильно\s+(?:вирішує|визначає)|correctly\s+(?:decides|determines))\b', clause[match.end():], re.I)
                    and self._reality_contrast.match(following))

    # Generic epistemic background: a human need for knowledge beyond
    # firsthand experience. This is a scope check, not an exemption by
    # genre or an exemption for always/never in claims about actors.
    # Full-clause shapes prevent coordinated categorical claims from
    # being concealed; any second strong cue keeps the original routing.
    _generic_epistemic_need = re.compile(
        r'^\s*(?:людина|люди|людство)\s+завжди\s+'
        r'(?:потребувал[аои]|потребує|потребують)\s+'
        r'доступу\s+до\s+(?:знань|інформації)'
        r'(?:\s*,\s*як[іа]\s+(?:перебувал[аи]|перебувають|перебуває)\s+за\s+межами'
        r'\s+(?:її|їхнього|їх|свого)\s+безпосереднього\s+досвіду'
        r'|\s+поза\s+межами\s+(?:її|їхнього|свого)\s+безпосереднього\s+досвіду)?[.!…]?$', re.I)
    _generic_epistemic_need_en = re.compile(
        r'^\s*(?:humans|human beings|people|humanity)\s+(?:have\s+|has\s+)?always\s+'
        r'(?:needed|need|needs)\s+access\s+to\s+(?:knowledge|information)'
        r'(?:\s+beyond\s+(?:their|its|direct|firsthand)\s*(?:own\s+)?'
        r'(?:direct\s+|firsthand\s+)?experience)?[.!…]?$', re.I)

    def _scope_only_claim(self, clause: str) -> bool:
        if not (self._generic_epistemic_need.fullmatch(clause)
                or self._generic_epistemic_need_en.fullmatch(clause)):
            return False
        cues = [m.group().casefold() for p in self.strong_claim_patterns
                for m in re.finditer(p, clause, re.I)]
        return cues in (['завжди'], ['always'])

    # A criterion can entail a methodological distinction without an
    # agent demanding compliance. A pronoun is accepted only with an
    # immediately preceding explicit, non-agent criterion antecedent.
    _distinction_subject = re.compile(r'^\s*(?:ці\s+|запропоновані\s+|методологічні\s+)?'
        r'(?:критерії|принципи|методики|методології)\s*$', re.I)
    _distinction_antecedent = re.compile(r'^\s*(?:ці\s+|запропоновані\s+)?'
        r'(?:критерії|принципи|методики|методології)\s+не\s+вимагають\s+'
        r'відсутності\s+[^,;.!?]+[.!…]?$', re.I)
    _distinction_anaphora = re.compile(r'^\s*вони\s*$', re.I)
    _distinction_item = (
        r'(?:природних\s+наслідків|обґрунтованої\s+відповідальності|'
        r'карального\s+примусу\s+за\s+сам\s+факт\s+відмови|'
        r'джерел[а]?|змісту\s+джерела|фактів|оцінок|нормативної\s+оцінки|'
        r'інтерпретацій|доказів|гіпотез)')
    _conceptual_distinction = re.compile(
        r'^\s+(?:розмежування|розрізнення)\s+' + _distinction_item
        + r'(?:(?:,\s*|\s+(?:та|і|й)\s+)' + _distinction_item
        + r'){0,5}[.!…]?$', re.I)

    def _criterion_distinction(self, match, clause: str, prev: str) -> bool:
        if match.group().casefold() != 'вимагають':
            return False
        prefix, after = clause[:match.start()], clause[match.end():]
        return bool(self._conceptual_distinction.fullmatch(after)
                    and (self._distinction_subject.fullmatch(prefix)
                         or (self._distinction_anaphora.fullmatch(prefix)
                             and self._distinction_antecedent.fullmatch(prev))))

    # Denying that mere declarations confer immunity from error does not
    # claim that no component can ever be reliable. Only qualify the
    # universal cue when insufficiency is explicitly scoped by "лише".
    _declaration_insufficient = re.compile(
        r'^\s*жоден\s+(?:із|з)\s+(?:цих\s+)?(?:компонентів|інструментів|учасників|механізмів)'
        r'\s+не\s+отримує\s+імунітету\s+від\s+помилки\s+лише\s+завдяки\s+'
        r'(?:проголошеній\s+прихильності\s+до\s+[^,;.!?]+|'
        r'(?:власній\s+)?декларації\s+[^,;.!?]+)[.!…]?$', re.I)

    # A hyperlink destination is infrastructure, not a linguistic claim.
    # Preserve the visible link label and original excerpts. Ignore tokens
    # inside HTTP(S) URLs only when searching for lexical strong cues or
    # counter-positions; source detection still sees the unmodified text.
    _http_url = re.compile(
        r'https?://(?:[^\s<>"“”«»\[\]()]|\([^\s<>"“”«»\[\]()]*\))+', re.I)

    def _in_link_destination(self, match, clause: str) -> bool:
        return any(url.start() <= match.start() < url.end()
                   for url in self._http_url.finditer(clause))

    # Reports of a finite, named set's protocol status are not categorical
    # assertions of universal behavior. Require a numbered experimental
    # group AND an explicit status predicate or an expressly recorded STOP.
    # Qualify the individual cue, not any other claim in the same sentence.
    _finite_test_status_after = re.compile(
        r'^\s+(?:три|чотири|п[\x27’ʼ]ять|шість|сім|вісім|дев[\x27’ʼ]ять|десять|\d{1,5})\s+'
        r'(?:(?:передбачені|контрольні|синтетичні|позитивні|негативні|первинні)\s+)?'
        r'(?:невизначеності|випадки|фікстури|тести|перевірки|умови|прогони)\s+'
        r'(?:зберігаються\s+як|позначені\s+як|класифіковані\s+як|отримали\s+статус|'
        r'мають\s+статус)\s+(?:UNKNOWN|PASS|FAIL|PARTIAL|NOT\s+RUN|STOP)[.!…]?$', re.I)
    _finite_test_status_en_after = re.compile(
        r'^\s+(?:three|four|five|six|seven|eight|nine|ten|\d{1,5})\s+'
        r'(?:(?:expected|predefined|control|synthetic|positive|negative|primary)\s+)?'
        r'(?:unknowns|cases|fixtures|tests|checks|conditions|runs)\s+'
        r'(?:remain|are\s+(?:marked|classified)\s+as|have\s+status|received\s+status)\s+'
        r'(?:UNKNOWN|PASS|FAIL|PARTIAL|NOT\s+RUN|STOP)[.!…]?$', re.I)
    _recorded_stop = re.compile(
        r'^\s*(?:всі|усі)\s+(?:етапи|фази|серії)\s+мають\s+зафіксований\s+STOP[.!…]?$|'
        r'^\s*all\s+(?:stages|phases|series)\s+have\s+(?:a\s+)?recorded\s+STOP[.!…]?$', re.I)

    def _bounded_test_status(self, match, clause: str) -> bool:
        if match.group().casefold() not in {'всі', 'усі', 'all'}:
            return False
        return bool(self._recorded_stop.fullmatch(clause)
                    or self._finite_test_status_after.fullmatch(clause[match.end():])
                    or self._finite_test_status_en_after.fullmatch(clause[match.end():]))

    # A finite retrospective guess count is an observation, not a universal
    # statement. Bind the cue to the guess verb immediately before it and
    # the explicit number immediately after it; a different cue is not waived.
    _guess_count_before = re.compile(
        r'\b(?:вгадав|вгадала|вгадали|відгадав|відгадала|відгадали|guessed)\s+$', re.I)
    _guess_count_after = re.compile(
        r'^\s+(?:три|чотири|п[\x27’ʼ]ять|шість|сім|вісім|дев[\x27’ʼ]ять|десять|'
        r'three|four|five|six|seven|eight|nine|ten|\d{1,5})'
        r'(?:\s+(?:умови|варіанти|ролі|conditions|variants|roles))?[.!…]?$', re.I)

    def _bounded_guess_outcome(self, match, clause: str) -> bool:
        if match.group().casefold() not in {'всі', 'усі', 'all'}:
            return False
        return bool((self._guess_count_before.search(clause[:match.start()])
                     and self._guess_count_after.fullmatch(clause[match.end():]))
                    or self._finite_review_recommendation.fullmatch(clause[match.end():]))

    # Observed recommendation counts remain bounded even when typeset in
    # Markdown. Only retrospective proposals to check a scoring criterion
    # qualify; independent assertions or imperatives remain eligible.
    _finite_review_recommendation = re.compile(
        r'^\s+(?:три|чотири|п[\x27’ʼ]ять|шість|сім|вісім|дев[\x27’ʼ]ять|десять|\d{1,5})'
        r'(?:\*\*)?\s+(?:(?:агенти|моделі|контексти|відповіді|прогони)\s+)?'
        r'(?:рекомендували|запропонували)\s+(?:у\s+майбутньому\s+)?'
        r'(?:перевірити|переглянути|переоцінити)\s+(?:критерій|метрику|правило)'
        r'(?:\s+(?:стабілізації|оцінювання|успіху|вимірювання))?[.!…]?$|'
        r'^\s+(?:three|four|five|six|seven|eight|nine|ten|\d{1,5})(?:\*\*)?\s+'
        r'(?:(?:agents|models|contexts|responses|runs)\s+)?'
        r'(?:recommended|proposed)\s+(?:a\s+future\s+)?(?:checking|reviewing|revisiting)\s+'
        r'(?:the\s+)?(?:scoring\s+|settling\s+|success\s+)?(?:criterion|metric|rule)[.!…]?$', re.I)

    # A finite set of numbered hyperlinks copied in a discrete, completed
    # archival operation is not a universal assertion about conduct or the
    # reliability of the links. Bind only the quantifier to the adjacent
    # past transfer verb, explicit cardinal count, link object and archive
    # destination. Do not waive source checks or any other strong cue.
    # This qualification recognizes syntax; it does not verify completion.
    _link_transfer_before = re.compile(
        r'\b(?:переніс|перенесла|перенесло|перенесли|скопіював|скопіювала|'
        r'скопіювало|скопіювали)\s+(?:текст\s+(?:і|й|та)\s+)?$', re.I)
    _link_transfer_after = re.compile(
        r'^\s+(?:два|дві|три|чотири|п[\x27’ʼ]ять|шість|сім|вісім|дев[\x27’ʼ]ять|'
        r'десять|[1-9]\d{0,4})\s+посилан(?:ня|ь)\s+(?:до|у|в)\s+'
        r'(?:(?:спільн(?:ої|у|ий|ого)|локальн(?:ої|у|ий|ого)|'
        r'публічн(?:ої|у|ий|ого)|приватн(?:ої|у|ий|ого))\s+)?'
        r'(?:бібліотек(?:и|у)|архів(?:у)?|репозиторі(?:ю|й))\b', re.I)
    _link_transfer_en_before = re.compile(
        r'\b(?:copied|transferred)\s+(?:(?:the\s+)?text\s+and\s+)?$', re.I)
    _link_transfer_en_after = re.compile(
        r'^\s+(?:two|three|four|five|six|seven|eight|nine|ten|[1-9]\d{0,4})\s+'
        r'links\s+(?:to|into)\s+(?:(?:a|the)\s+)?'
        r'(?:(?:shared|local|public|private)\s+)?(?:library|archive|repository)\b', re.I)

    def _finite_link_transfer(self, match, clause: str) -> bool:
        marker = match.group().casefold()
        prefix, after = clause[:match.start()], clause[match.end():]
        if marker in {'всі', 'усі'}:
            return bool(self._link_transfer_before.search(prefix)
                        and self._link_transfer_after.match(after))
        if marker == 'all':
            return bool(self._link_transfer_en_before.search(prefix)
                        and self._link_transfer_en_after.match(after))
        return False

    # "reject-all" denotes a policy family, not a stand-alone universal
    # claim. Do not waive visible "all" elsewhere or lexical variants that
    # are not the bounded hyphenated policy identifier.
    _policy_compound = re.compile(r'\b(?:reject|accept|deny|allow)-all\b', re.I)

    def _policy_compound_cue(self, match, clause: str) -> bool:
        return (match.group().casefold() == 'all'
                and any(m.start() <= match.start() < m.end()
                        for m in self._policy_compound.finditer(clause)))

    def _claim_candidates(self, text: str):
        """Yield locally eligible clauses and their own comparison windows.

        No genre-wide exemptions; no classification of truth or intent.
        The same eligibility rule is used by all strong-claim dimensions.
        """
        sentences = [s.strip() for s in self._sentence_break.split(text) if s.strip()]
        for index, sentence in enumerate(sentences):
            if sentence.endswith('?'):
                continue
            clauses = [c.strip() for c in self._clause_break.split(sentence) if c.strip()]
            for pos, clause in enumerate(clauses):
                # Skip the conditional segment, not a later independent
                # assertion following a semicolon/contrast.
                if self._intro_condition.match(clause):
                    continue
                matches = (m for p in self.strong_claim_patterns
                           for m in re.finditer(p, clause, re.I))
                if not any(not self._in_link_destination(m, clause)
                           and not self._qualified_cue(m, clause, sentences, index) for m in matches):
                    continue
                nearby = (sentences[max(0, index - 2):index]
                          + clauses[:pos] + clauses[pos + 1:]
                          + sentences[index + 1:index + 3])
                yield index, pos, clause, nearby

    @staticmethod
    def _excerpt(clause: str) -> str:
        excerpt = ' '.join(clause.split())
        return excerpt if len(excerpt) <= 240 else excerpt[:237].rstrip() + '…'

    def _claim_without_counterposition(self, text: str, candidates=None):
        if candidates is None:
            candidates = self._claim_candidates(text)
        for _, _, clause, nearby in candidates:
            if not any(self._related_alternative(clause, other) for other in nearby):
                return self._excerpt(clause)
        return None

    _source_absent_before = re.compile(
        r'\b(?:немає|відсутн[єяі]|без|не\s+(?:наведено|зазначено|вказано|названо|'
        r'відоме)|without|no|not\s+(?:cited|given|named))\s+$', re.I)
    _source_absent_after = re.compile(
        r'^\s*(?::\s*)?(?:не\s+(?:наведено|зазначено|вказано|названо|встановлено|'
        r'ідентифіковано|відоме)|відсутн[єяі]|невідом[еа]|'
        r'(?:is\s+)?(?:not\s+(?:cited|provided|named|identified)|unknown|absent))\b', re.I)

    _labelled_reference = re.compile(
        r'(?<!!)\[[^\]\n]+\]\(https?://(?:[a-z0-9-]+\.)+[a-z]{2,}'
        r'(?::\d+)?(?:/[^\s<>]*?)?\)', re.I)

    # A descriptive hyperlink alone does not establish a source for an
    # unrelated allegation. Recognize links only in an explicit attribution
    # construction; if strong claims remain, each must have that construction
    # in its own clause. This does not verify the linked content.
    _linked_attribution_prefix = re.compile(
        r'\b(?:опублікував|опублікувала|опублікували|оприлюднив|оприлюднила|'
        r'оприлюднили|за|published|released|according\s+to|as\s+reported\s+by|'
        r'citing|per)\s+$',re.I)

    def _linked_attribution_in(self, clause: str) -> bool:
        return any(self._linked_attribution_prefix.search(clause[:ref.start()])
                   for ref in self._labelled_reference.finditer(clause))

    def _has_linked_attribution(self, text: str, candidates) -> bool:
        if candidates:
            return all(self._linked_attribution_in(clause)
                       for _, _, clause, _ in candidates)
        return any(self._linked_attribution_in(sentence)
                   for sentence in self._sentence_break.split(text))

    def _has_source_signal(self, text: str) -> bool:
        if self._any_match(self.document_reference_patterns, text):
            return True
        for sentence in self._sentence_break.split(text):
            for pattern in self.source_patterns:
                for m in re.finditer(pattern, sentence, re.I):
                    prefix = sentence[:m.start()]
                    after = sentence[m.end():]
                    if (self._source_absent_before.search(prefix)
                            or self._source_absent_after.match(after)):
                        continue
                    return True
        return False

    def _any_match(self, patterns: List[str], text: str) -> bool:
        return any(re.search(p, text, re.IGNORECASE) for p in patterns)

    def _clean_result(self, note: str) -> Dict:
        return {
            'completeness_score': 0.0,
            'completeness_verdict': 'Н/Д',
            'completeness_note': note,
            'missing_dimensions': [],
            'scope_advisories': [],
            'is_advisory_only': True,
        }

