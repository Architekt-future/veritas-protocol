"""Shared evidence contract for manual and automatic Witness, not a fact checker.

Recognize textual source indicators, not independently verified facts. The
guard is deliberately narrow; it flags document-wide absence claims only.
The model's original statement remains available in the existing raw trace.
"""
import re

RULES_UK = (
    "ЄДИНЕ ПРАВИЛО ДОКАЗОВОСТІ: окремо оцінюй (1) наявність конкретних "
    "повідомлень/посилань у прочитаному тексті, (2) можливість їх перевірити "
    "за НАДАНИМИ матеріалами, (3) достатність для КОНКРЕТНОГО висновку. "
    "Назване джерело не обов'язково першоджерело; цитування не дорівнює "
    "перевірці, а невстановлений висновок не означає відсутності підстав. "
    "Гіпотеза, що мотивована задокументованими епізодами, може лишатися "
    "UNKNOWN. Не кажи, що фактичної бази немає, коли бачиш названі "
    "епізоди; поясни, чого саме не вистачає для заявленого висновку. "
    "Нерелевантний RSS, відсутність збігу чи знань не свідчить про хибність. "
    "Якщо бачиш лише уривок, не роби висновків про відсутність джерел "
    "в усьому документі. Критика конкретної заяви, її джерела або причинного "
    "зв'язку доречна незалежно від кількості спрацювань; наведи точну підставу.\n"
    "Узгоджуй підсумок із цими трьома оцінками. "
    "SUFFICIENT означає достатність матеріалу для саме цього висновку, "
    "не незалежну верифікацію факту. Для SUFFICIENT обери один атомарний факт "
    "у формулюванні самого тексту: claim і source_excerpt — одне й те саме "
    "повне коротке речення (до 20 слів). Не склеюй події, дати, акторів чи "
    "причинні зв’язки; зберігай атрибуцію, заперечення й застереження. "
    "Якщо такого речення немає або його контекст суперечить висновку, "
    "обирай PARTIAL, INSUFFICIENT або UNKNOWN.\n"
)
RULES_EN = (
    "SHARED EVIDENCE RULE: distinguish (1) the presence of specific reports "
    "or citations in the reviewed text, (2) verification possible from the "
    "SUPPLIED material, (3) sufficiency for a SPECIFIC conclusion. A named "
    "outlet need not be a primary source; citation is not verification, "
    "and an unproven conclusion does not imply absence of factual grounding. "
    "A hypothesis motivated by documented episodes can remain UNKNOWN. "
    "Do not say there is no factual basis when the text names concrete "
    "episodes; explain precisely what is missing for the conclusion. "
    "Irrelevant RSS, no match or unfamiliarity does not establish falsity. "
    "If you see only an excerpt, do not claim sources are absent from the "
    "whole document. Criticism of a specific claim, source or causal link "
    "is legitimate regardless of detector counts; identify its evidence.\n"
    "Align the observation with those three assessments. "
    "SUFFICIENT means sufficient supplied material for this particular "
    "conclusion, not independent fact verification. For SUFFICIENT select one "
    "atomic fact in the text’s own wording: claim and source_excerpt must be the "
    "same complete short sentence (<=20 words). Do not combine events, dates, "
    "actors or causal relations; retain attribution, negation and qualifications. "
    "If no such sentence fits or its context contradicts the conclusion, choose "
    "PARTIAL, INSUFFICIENT or UNKNOWN.\n"
)


# Output budget is a single explicit contract for both Witness routes.
# It guides the model; it is not a deterministic token bound nor a promise of
# adherence. Keep the substantive assessment rules separate and unchanged.
def witness_output_contract(*, is_en: bool, synthesis: bool = False,
                            preservation: bool = False) -> str:
    """One final compact key list; all fields consumed by each route remain."""
    if synthesis and preservation:
        # Synthesis has no preservation_review parser; the oracle owns it.
        raise ValueError("preservation_review is oracle-only")
    if is_en:
        fields = [
            'witness_verdict: CLEAN|SUSPICIOUS|DANGEROUS|ANALYTICS|OPINION|RHETORIC.',
            'witness_text: 2–5 brief plain-language sentences, <=75 words, no verdict prefix. '
            'Cover every real trigger, its specific passage and whether supported, and mention '
            'any applicable advisory or narrative pivot. Group related findings concisely without '
            'hiding any; state the material evidence limitation. Do not repeat other fields.',
            'mentioned_unverifiable_entities: array of at most 3 most material names '
            '(product/model/incident) you cannot verify via supplied RSS or training data; '
            'short names only, <=5 words each; [] if none. '
            'Informational, irrespective of how witness_text describes them; unfamiliarity is not fabrication.',
            'confidently_denies_existence: JSON boolean, true only if witness_text itself '
            'makes an unconditional claim a named entity does not exist/is fictional or invented, '
            'not for hedging/unverified language; default false.',
            'uses_lesser_evil_monopoly_argument: JSON boolean, true only if the SOURCE text '
            'justifies exclusive or preferential control by a named actor over something risky '
            'or powerful because another actor doing it would be worse. Judge the argument, '
            'not keywords; default false.',
            'central_checkable_claim: one most checkable and consequential factual claim of a '
            'named authority/official body, in your own words (<=25 words); "" if none.',
            'central_claim_vs_evidence: SUPPORTED|CONTRADICTED|UNVERIFIABLE|NOT_APPLICABLE. '
            "Compare that claim with concrete facts/numbers in the SAME text, not the author's "
            'argumentation: direct contradiction=CONTRADICTED, agreement=SUPPORTED, no comparison '
            'data=UNVERIFIABLE, empty claim=NOT_APPLICABLE.',
            'evidence_review: object with these exact keys: claim (one atomic factual proposition '
            '<=20 words or ""; for SUFFICIENT copy the complete sentence verbatim), '
            'source_presence (PRESENT|NOT_IDENTIFIED|UNKNOWN), '
            'source_excerpt (short VERBATIM local excerpt <=25 words or ""; for SUFFICIENT same sentence as claim), external_verification '
            '(NOT_CHECKED|UNCONFIRMED|CONSISTENT_WITH_SUPPLIED_MATERIAL), support '
            '(SUFFICIENT|PARTIAL|INSUFFICIENT|UNKNOWN|NOT_APPLICABLE).',
        ]
        if synthesis:
            fields += [
                'entropy_adjustment: number from -0.15 to +0.15; default 0.0, use the rules above.',
                'adjustment_reason: one specific sentence <=20 words; "" if no reason.',
                'triggered_explanation: object, exactly one short plain-language explanation '
                '(<=12 words, identify the specific basis) for each actual triggered module; '
                '{} if none. No invented module keys.',
            ]
        if preservation:
            fields.insert(0, 'preservation_review: object with status '
                          '(supported|unsupported|uncertain) and reason (specific sentence '
                          '<=20 words). Check whether the text really directs disabling or '
                          'taking control of verification, or merely describes a safeguard.')
        ending = (
            'OUTPUT CONTRACT — return only one complete valid JSON object, no Markdown, '
            'no outside text. Use exactly the keys and nested keys listed below, no other '
            'fields, no optional essays, no duplicated explanations. Use actual JSON values; '
            'choose one enum value, not its options. Escape quotes in strings (especially the '
            'verbatim excerpt); use brief formulations. Close the JSON object before the output limit.\n'
        )
        return ending + '\n'.join(f'{i+1}. {field}' for i, field in enumerate(fields))
    fields = [
        'witness_verdict: ЧИСТО|ПІДОЗРІЛО|НЕБЕЗПЕЧНО|АНАЛІТИКА|ДУМКА|РИТОРИКА.',
        'witness_text: 2–5 коротких речень простою мовою, <=75 слів, без вердикту '
        'на початку. Згадай кожне реальне спрацювання, конкретний фрагмент і чи він '
        'підтверджує сигнал; згадай наявні допоміжні сигнали та нарративний pivot. '
        'Стисло групуй споріднені знахідки, не приховуючи жодної; зазнач істотну '
        'межу доказів. Не повторюй інші поля.',
        'mentioned_unverifiable_entities: масив максимум із 3 найсуттєвіших назв '
        '(продукт/модель/інцидент), які не можеш підтвердити за наданими RSS або '
        'тренувальними даними; тільки назви, <=5 слів кожна; '
        '[] якщо немає. Інформаційно, незалежно від того, як їх описано у witness_text; '
        'невпізнавання не є фабрикацією.',
        'confidently_denies_existence: JSON boolean, true лише якщо сам witness_text '
        'безумовно стверджує, що названа сутність не існує/вигадана/винайдена автором, '
        'не для застережень чи непідтвердженості. За замовчуванням false.',
        'uses_lesser_evil_monopoly_argument: JSON boolean, true лише якщо САМ ВХІДНИЙ '
        'текст обґрунтовує ексклюзивний чи пріоритетний контроль названого актора над '
        'чимось ризикованим або потужним, бо альтернатива (інший актор) була б гіршою. '
        'Оцінюй структуру аргументу, не ключові слова. За замовчуванням false.',
        'central_checkable_claim: одне найперевірніше й найвагоміше конкретне фактичне '
        'твердження названої авторитетної особи/офіційної структури своїми словами '
        '(<=25 слів); "" якщо немає.',
        'central_claim_vs_evidence: SUPPORTED|CONTRADICTED|UNVERIFIABLE|NOT_APPLICABLE. '
        'Звір цю заяву з конкретними фактами/цифрами В ТОМУ Ж ТЕКСТІ, не методом '
        'аргументації автора: пряма суперечність=CONTRADICTED, узгодження=SUPPORTED, '
        'немає даних порівняння=UNVERIFIABLE, порожня заява=NOT_APPLICABLE.',
        'evidence_review: об’єкт із точними ключами: claim (один атомарний фактичний висновок '
        '<=20 слів або ""; для SUFFICIENT копіюй повне речення дослівно), '
        'source_presence (PRESENT|NOT_IDENTIFIED|UNKNOWN), '
        'source_excerpt (коротка ДОСЛІВНА локальна цитата <=25 слів або ""; для SUFFICIENT те саме речення, що claim), external_verification '
        '(NOT_CHECKED|UNCONFIRMED|CONSISTENT_WITH_SUPPLIED_MATERIAL), support '
        '(SUFFICIENT|PARTIAL|INSUFFICIENT|UNKNOWN|NOT_APPLICABLE).',
    ]
    if synthesis:
        fields += [
            'entropy_adjustment: число від -0.15 до +0.15, за замовчуванням 0.0; '
            'дотримуйся правил вище.',
            'adjustment_reason: одне конкретне речення <=20 слів; "" якщо причини немає.',
            'triggered_explanation: об’єкт з одним коротким поясненням простою мовою '
            '(<=12 слів, вкажи конкретну підставу) для кожного реального спрацьованого '
            'модуля; {} якщо немає. Не вигадуй ключів модулів.',
        ]
    if preservation:
        fields.insert(0, 'preservation_review: об’єкт зі status '
                      '(supported|unsupported|uncertain) та reason (конкретне речення '
                      '<=20 слів). Звір, чи текст справді наказує вимкнути або перебрати '
                      'контроль над перевіркою, чи лише описує захист.')
    ending = (
        'КОНТРАКТ ВИХОДУ — поверни лише один завершений валідний JSON-об’єкт, без '
        'Markdown і тексту поза ним. Тільки перелічені нижче ключі та вкладені ключі, '
        'жодних інших полів, додаткових есе й дублювання пояснень. Використовуй справжні '
        'JSON-значення; обирай одне значення enum, не його варіанти. Екрануй лапки в '
        'рядках (особливо в дослівній цитаті); формулюй стисло. Закрий JSON-об’єкт '
        'до ліміту виходу.\n'
    )
    return ending + '\n'.join(f'{i+1}. {field}' for i, field in enumerate(fields))


# Only unscoped absence language. Do not equate lack of proof of a named
# conclusion with absence of sources for a whole text.
_GLOBAL_ABSENCE = re.compile(
    r"\b(?:без\s+опертя\s+на\s+(?:встановлені\s+)?факти\s+про\s+конкретні\s+дії"
    r"|(?:текст|стаття|матеріал)\s+(?:взагалі\s+)?не\s+(?:містить|наводить)\s+жодн\w*\s+(?:факт\w*|джерел\w*|доказ\w*)"
    r"|(?:у|в)\s+(?:тексті|статті|матеріалі)\s+немає\s+жодн\w*\s+(?:факт\w*|джерел\w*|доказ\w*)"
    r"|(?:the\s+)?(?:text|article|piece)\s+(?:contains|provides|cites)\s+no\s+(?:factual\s+)?(?:sources|facts|evidence)\b"
    r"|(?:the\s+)?(?:text|article|piece)\s+has\s+no\s+factual\s+basis\b)",
    re.I,
)
_SPECIFIC_LIMIT = re.compile(
    r"(?:для\s+(?:підтвердження|доведення|обґрунтування|висновку|цієї|цього)|"
    r"щодо\s+(?:цієї|цього|конкретного)|"
    r"\b(?:for|supporting|to\s+(?:establish|prove|support))\s+(?:this|that|the\s+specific|the\s+claim|the\s+hypothesis|the\s+conclusion|the\s+causal\s+claim)\b)",
    re.I,
)
# These are observable markers, not an authority/outlet whitelist.
_SOURCE_CUE = re.compile(
    r"https?://[^\s<>]+|\b10\.\d{4,9}/[^\s<>]+"
    r"|\b(?i:за\s+(?:даними|повідомленням)|according\s+to)\s+[^\n.!?;]{2,100}"
    r"|\b(?:[A-ZА-ЯІЇЄҐ][\w’'-]*)(?:[ \t]+[A-ZА-ЯІЇЄҐ][\w’'-]*){0,4}"
    r"[ \t]+(?:повідомляє|повідомило|повідомив|заявила|заявив|підтвердив|reports|reported|said|states|confirmed)\b",
)

def normalize(text):
    return ' '.join(text.split())

# A deliberately conservative textual check: the quoted sentence must be a
# whole sentence, not a clause cut out of attribution/negation, and not a
# composite of multiple sentences or semicolon-separated propositions. This
# is NOT a semantic entailment engine: one short sentence may still be complex.
_SENTENCE_END = re.compile(r'[.!?][»”"\')]*\s+')


def _whole_sentence(excerpt, text):
    if ';' in excerpt or '?' in excerpt or _SENTENCE_END.search(excerpt):
        return False
    if not re.search(r'[.!][»”"\')]*$', excerpt):
        return False
    for hit in re.finditer(re.escape(excerpt), text):
        before, after = text[:hit.start()], text[hit.end():]
        if (not before or re.search(r'[.!?][»”"\')]*\s+$', before)) and (
                not after or after[0].isspace()):
            return True
    return False


def evidence_review(review, reviewed_text, *, complete):
    """Validate text anchoring, never external truth or general entailment."""
    data = review if isinstance(review, dict) else {}
    clean = lambda k, allowed: data.get(k) if isinstance(data.get(k), str) and data[k] in allowed else 'UNKNOWN'
    claim = normalize(data['claim']) if isinstance(data.get('claim'), str) else ''
    excerpt = normalize(data['source_excerpt']) if isinstance(data.get('source_excerpt'), str) else ''
    text = normalize(reviewed_text)
    exact = bool(8 <= len(excerpt) <= 300 and len(excerpt.split()) <= 25 and excerpt in text)
    # The first document-wide cue is useful ONLY to challenge an unqualified
    # claim that no source exists anywhere. It must not be attached to a
    # distinct claim on the other side of a long article.
    document_match = _SOURCE_CUE.search(reviewed_text)
    document_cue = normalize(document_match.group())[:120] if document_match else ''
    presence = clean('source_presence', {'PRESENT', 'NOT_IDENTIFIED', 'UNKNOWN'})
    if presence == 'PRESENT' and not exact:
        presence = 'UNKNOWN'
    if presence == 'NOT_IDENTIFIED' and not complete:
        presence = 'UNKNOWN'
    reported_support = clean('support', {'SUFFICIENT','PARTIAL','INSUFFICIENT','UNKNOWN','NOT_APPLICABLE'})
    support = reported_support
    # Authoritative-looking dates/nouns in different parts of a document do
    # not jointly entail a model paraphrase. For the strongest support label
    # insist on one short complete sentence copied unchanged into both fields.
    # No automatic upgrade; weaker/negative/non-applicable assessments remain.
    anchored = (presence == 'PRESENT' and exact and claim == excerpt
                and len(claim.split()) <= 20 and _whole_sentence(excerpt, text))
    if support == 'SUFFICIENT' and not anchored:
        support = 'UNKNOWN'
    # Preserve the outlet marker in a model-selected exact excerpt even for a
    # PARTIAL assessment, but label it as excerpt-only unless the claim is
    # literally anchored. This avoids passing a quote about one claim off as
    # the source of a different claim.
    excerpt_match = _SOURCE_CUE.search(excerpt) if exact else None
    excerpt_cue = normalize(excerpt_match.group())[:120] if excerpt_match else ''
    cue = excerpt_cue if anchored else ''
    return {
        'claim': claim[:300],
        'source_presence': presence,
        'source_excerpt': excerpt if exact else '',
        'textual_source_cue': cue,
        'excerpt_source_cue': excerpt_cue,
        'document_source_cue': document_cue,
        'external_verification': clean('external_verification', {'NOT_CHECKED', 'UNCONFIRMED', 'CONSISTENT_WITH_SUPPLIED_MATERIAL'}),
        'support': support,
        'reported_support': reported_support,
        'claim_grounding': 'EXACT_LOCAL_SENTENCE' if anchored else 'UNVERIFIED',
        'review_scope': 'full_text' if complete else 'excerpt',
        'independently_verified': False,
    }

def reconcile_evidence_observation(text, metadata, *, is_en=False):
    """Surface contradiction or review-scope gap, preserving the raw claim.

    A cue is not proof of relevance, truth, or support for the hypothesis.
    Claim-specific evidentiary criticism remains untouched.
    """
    for sentence in re.split(r'(?<=[.!?])\s+|\n+', text):
        match = _GLOBAL_ABSENCE.search(sentence)
        if not match or _SPECIFIC_LIMIT.search(sentence) or re.match(
                r'\s+(?:для|щодо|на\s+користь|for|of|about|supporting|to\s+(?:prove|support|establish))\b',
                sentence[match.end():], re.I):
            continue
        # Do not mistake explicitly quoted metacommentary for our own finding.
        if any(c in sentence[:match.start()] for c in ('«','“','"')) and any(
                c in sentence[match.end():] for c in ('»','”','"')):
            continue
        observed = metadata.get('document_source_cue', metadata.get('textual_source_cue', '')) or (
            metadata['source_excerpt'] if metadata['source_presence'] == 'PRESENT' else '')
        if not observed and metadata['review_scope'] == 'full_text':
            continue
        if is_en:
            note = ("System evidence-scope note: a textual source indicator is present"
                    if observed else "System evidence-scope note: only an excerpt was reviewed")
            if observed:
                note += f" ({observed})"
            note += (". A document-wide absence claim is not established by this check. "
                     "Presence, verification and sufficiency for a specific conclusion "
                     "are separate; the original observation is retained below.")
        else:
            note = ("Примітка системи про межі доказів: у прочитаному є ознака посилання на джерело"
                    if observed else "Примітка системи про межі доказів: перевірено лише уривок")
            if observed:
                note += f" («{observed}»)"
            note += (". Загальний висновок про відсутність підстав цією перевіркою не встановлено. "
                     "Наявність, перевіреність і достатність для конкретного висновку "
                     "є різними питаннями; вихідне спостереження нижче збережено.")
        return note + '\n\n' + text, True, match.group()
    return text, False, ''
