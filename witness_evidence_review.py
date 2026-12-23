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
    "Узгоджуй підсумок із цими трьома оцінками. У JSON додай evidence_review: "
    "{claim: конкретний висновок або порожньо; source_presence: "
    "PRESENT|NOT_IDENTIFIED|UNKNOWN; source_excerpt: коротка ДОСЛІВНА "
    "цитата з прочитаного тексту або порожньо; external_verification: "
    "NOT_CHECKED|UNCONFIRMED|CONSISTENT_WITH_SUPPLIED_MATERIAL; "
    "support: SUFFICIENT|PARTIAL|INSUFFICIENT|UNKNOWN|NOT_APPLICABLE}. "
    "SUFFICIENT означає лише достатність наведеного матеріалу для саме "
    "цього висновку, не незалежну верифікацію факту.\n"
    "Повертай тільки явно запитані ключі JSON; жодних додаткових масивів, "
    "пояснень чи дублювання. Вибери один найважливіший висновок, "
    "коротку дослівну цитату (до 25 слів), максимум 3 нерозпізнані сутності. "
    "Для witness_text до 90 слів, решта текстових полів до 30 слів кожне. "
    "Обов’язково закрий JSON.\n"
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
    "Align the observation with those three assessments. Include evidence_review "
    "in JSON: {claim: specific conclusion or empty; source_presence: "
    "PRESENT|NOT_IDENTIFIED|UNKNOWN; source_excerpt: short VERBATIM excerpt "
    "from reviewed text or empty; external_verification: "
    "NOT_CHECKED|UNCONFIRMED|CONSISTENT_WITH_SUPPLIED_MATERIAL; "
    "support: SUFFICIENT|PARTIAL|INSUFFICIENT|UNKNOWN|NOT_APPLICABLE}. "
    "SUFFICIENT means sufficient supplied material for that particular "
    "conclusion, not independent fact verification.\n"
    "Return only explicitly requested JSON keys; no additional arrays, "
    "explanations, or duplication. Choose one central claim, a short verbatim "
    "excerpt (up to 25 words), at most 3 unrecognized entities. "
    "Keep witness_text within 90 words and other text fields within 30 words each. "
    "Always close the JSON object.\n"
)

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

def evidence_review(review, reviewed_text, *, complete):
    """Report only validated textual excerpt presence; never certify truth."""
    data = review if isinstance(review, dict) else {}
    clean = lambda k, allowed: data.get(k) if isinstance(data.get(k), str) and data[k] in allowed else 'UNKNOWN'
    claim = data.get('claim') if isinstance(data.get('claim'), str) else ''
    excerpt = data.get('source_excerpt') if isinstance(data.get('source_excerpt'), str) else ''
    excerpt = normalize(excerpt)[:300]
    exact = bool(excerpt and len(excerpt) >= 8 and excerpt in normalize(reviewed_text))
    cue_match = _SOURCE_CUE.search(reviewed_text)
    cue = normalize(cue_match.group())[:120] if cue_match else ''
    presence = clean('source_presence', {'PRESENT', 'NOT_IDENTIFIED', 'UNKNOWN'})
    if presence == 'PRESENT' and not exact:
        presence = 'UNKNOWN'
    if presence == 'NOT_IDENTIFIED' and not complete:
        presence = 'UNKNOWN'
    return {
        'claim': normalize(claim)[:300],
        'source_presence': presence,
        'source_excerpt': excerpt if exact else '',
        'textual_source_cue': cue,
        'external_verification': clean('external_verification', {'NOT_CHECKED', 'UNCONFIRMED', 'CONSISTENT_WITH_SUPPLIED_MATERIAL'}),
        'support': clean('support', {'SUFFICIENT','PARTIAL','INSUFFICIENT','UNKNOWN','NOT_APPLICABLE'}),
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
        observed = metadata['textual_source_cue'] or (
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
