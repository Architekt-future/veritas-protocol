"""
Veritas — LAUNDERED_CLAIM Detector v1.0
========================================
Патерн: заява зацікавленої сторони подається як опис реальності.
"Розтин показав що пацієнт помер від розтину" — коли суб'єкт конфлікту
оголошує факти про реальність через власні слова, а медіа транслює це
без маркування як позицію.

Класичні форми:
  - Пєсков каже "права немає" → заголовок "міжнародне право припинило існування"
  - Кремль заявляє "Україна атакувала" → "Україна атакувала"
  - Компанія каже "продукт безпечний" → "продукт безпечний"

SIGNALS:
  1. Джерело є стороною конфлікту (агресор, відповідач, зацікавлена сторона)
  2. Заява подана як факт про зовнішню реальність, не як думка
  3. Відсутнє або слабке маркування авторства твердження
  4. Заголовок або лід відтворює твердження без лапок / атрибуції

PENALTY: epistemic 0.20–0.35 (залежно від кількості сигналів)
"""

import re
from dataclasses import dataclass, field
from typing import List, Tuple

@dataclass
class LaunderedClaimResult:
    score: float = 0.0
    verdict: str = 'CLEAN'
    signals: List[str] = field(default_factory=list)
    explanation: str = ''
    is_flagged: bool = False
    # Незалежно від фінального score/verdict: чи є в тексті сторона активного
    # конфлікту серед цитованих джерел. Це не ознака маніпуляції сама по собі
    # (атрибуція може бути бездоганною) — а окремий, нейтральний контекстний
    # факт, вартий показу читачеві незалежно від manipulation-скору.
    conflict_sources: List[str] = field(default_factory=list)


class LaunderedClaimDetector:
    """
    Детектор відмивання тверджень через медіа-трансляцію.
    """

    # Джерела що є сторонами конфліктів / зацікавленими сторонами
    # (лишається як допоміжний, вже відомий сигнал — але більше не єдиний.
    #  Основний механізм тепер симетрична евристика нижче: сутність вважається
    #  "стороною конфлікту" не тому, що вона в цьому списку, а тому, що вона
    #  ОДНОЧАСНО (а) названа суб'єктом звинувачення/причетності в тексті,
    #  і (б) сама цитується як джерело коментаря про ту саму подію —
    #  незалежно від того, хто саме це: Кремль, Держдеп США чи корпорація.)
    CONFLICT_SOURCES_UK = [
        # Російські державні актори
        'кремль', 'путін', 'пєсков', 'лавров', 'медведєв', 'захарова',
        'міноборони росії', 'міноборони рф', 'генштаб росії',
        'офіс президента росії', 'держдума', 'мзс росії',
        # Інші державні актори конфліктів
        'іранське міністерство', 'тегеран заявив', 'пхеньян',
        'північна корея', 'китайський мзс', 'режим асада',
        # Недержавні актори
        'хамас', 'хезболла', 'талібан', 'іділ', 'вагнер',
    ]
    CONFLICT_SOURCES_EN = [
        # Russian state actors
        'kremlin', 'putin', 'peskov', 'lavrov', 'medvedev', 'zakharova',
        'russian defense ministry', 'russian mod', 'russian general staff',
        'state duma', 'russian foreign ministry',
        # Other state conflict actors
        'iranian foreign ministry', 'tehran said', 'pyongyang',
        'north korea', 'chinese foreign ministry', 'beijing spokesperson',
        'syrian government', 'venezuelan government',
        # Non-state conflict actors
        'hamas', 'hezbollah', 'taliban', 'isis', 'wagner group',
    ]

    # Generic job titles describe a role, not the identity or interest of
    # a source. They must never join the known-party list by word match.
    # A local attribution can establish a concrete interest, e.g. a
    # manufacturer speaking about the safety of its own product. The
    # existing symmetric named-entity route remains independent of this
    # scoped fallback.
    _ROLE_UK = re.compile(
        r'\b(?:речник\w*|речниц\w*|прес[- ](?:служб|секретар)\w*|'
        r'представник\w*|виробник\w*|розробник\w*)\b', re.I)
    _ROLE_EN = re.compile(
        r'\b(?:spokesperson|spokesman|spokeswoman|press office|press secretary|'
        r'representative|manufacturer|developer)\b', re.I)
    _ROLE_VERB_UK = re.compile(
        r'\b(?:заяв(?:ив|ила|или|ляє|ляють)|сказа(?:в|ла|ли)|'
        r'повідом(?:ив|ила|или|ляє|ляють)|стверджу(?:є|ють|вав|вала)|'
        r'запевн(?:ив|ила|или|яє|яють)|наголос(?:ив|ила|или)|'
        r'запереч(?:ив|ила|или|ує|ують)|відкин(?:ув|ула|ули)|'
        r'спросту(?:вав|вала|вали|є|ють))\b', re.I)
    _ROLE_VERB_EN = re.compile(
        r'\b(?:said|stated|claimed|reported|asserted|assured|insisted|'
        r'denied|denies|rejected|rejects|refuted|refutes)\b', re.I)
    _ROLE_BOUNDARY = re.compile(r'[;!?]|,\s*(?:але|проте|однак|а|but|however|and)\b', re.I)
    _PRODUCER_UK = re.compile(r'\b(?:виробник\w*|розробник\w*)\b', re.I)
    _PRODUCER_EN = re.compile(r'\b(?:manufacturer|developer)\b', re.I)
    _PRODUCT_OWNER_EN = re.compile(
        r"\b([A-Z][a-zA-Z0-9-]*)['’]s\s+(?:product|drug|vaccine|device)\b")
    _PRODUCT_OWNER_UK = re.compile(
        r'\b(?:продукт\w*|препарат\w*|виріб)\s+([A-Z][a-zA-Z0-9-]*)\b')
    _OWN_PRODUCT_UK = re.compile(
        r'\b(?:наш\w*|св[іо]\w*|його|її|їхн\w*)\s+'
        r'(?:продукт\w*|препарат\w*|виріб|вироб\w*|ліки|дослідженн\w*)\b', re.I)
    _OWN_PRODUCT_EN = re.compile(
        r'\b(?:our|its|their)\s+(?:product|drug|vaccine|treatment|device|research|data)\b', re.I)
    _PRODUCT_ASSURANCE_UK = re.compile(
        r'\b(?:безпечн\w*|ефективн\w*|не\s+має\s+(?:ризик\w*|побічн\w*)|'
        r'відсутн\w*\s+(?:ризик\w*|побічн\w*)|'
        r'відповіда\w*\s+(?:всім|усім)\s+(?:вимог\w*|стандарт\w*))\b', re.I)
    _PRODUCT_ASSURANCE_EN = re.compile(
        r'\b(?:safe|effective|proven|no\s+(?:side effects|risks|dangers)|'
        r'(?:meets|exceeds)\s+all\s+(?:safety|regulatory|quality)\s+standards)\b', re.I)
    _PRODUCT_TOPIC_UK = re.compile(r'\b(?:продукт\w*|препарат\w*|виріб|вироб\w*|ліки|дослідженн\w*)\b', re.I)
    _PRODUCT_TOPIC_EN = re.compile(r'\b(?:product|drug|vaccine|treatment|device|research|data)\b', re.I)
    _OTHER_PRODUCT_UK = re.compile(
        r'\b(?:продукт\w*|препарат\w*)\s+(?:іншої\s+компанії|конкурент\w*)\b|'
        r'\b(?:іншої\s+компанії|конкурент\w*)\s+(?:продукт\w*|препарат\w*)\b', re.I)
    _OTHER_PRODUCT_EN = re.compile(
        r"\b(?:another company|a competitor|the competitor|competitor)['’]s\s+"
        r"(?:product|drug|vaccine|device)\b", re.I)
    # A lowercase institutional description can be a concrete party
    # when the immediately preceding account accuses that very actor.
    # Do not infer identity merely from 'the government spokesman'.
    _AFFILIATION_UK = {
        'уряду': 'уряд', 'влади': 'влада', 'міністерства': 'міністерство',
        'компанії': 'компанія', 'фірми': 'фірма'
    }
    _INFLECTED_KNOWN_UK = {
        'кремля': 'кремль', 'кремлю': 'кремль', 'кремлем': 'кремль',
        'путіна': 'путін', 'путіну': 'путін', 'пєскова': 'пєсков'
    }
    _EXPLICIT_DENIAL_UK = re.compile(
        r'^(?:запереч\w*|відкин\w*|спросту\w*)\s+(?:(?:свою|власну|свої|власні)\s+)?'
        r'(?:причетність|провину|відповідальність|звинувачення)\b', re.I)
    _EXPLICIT_DENIAL_EN = re.compile(
        r'^(?:denied|denies|rejected|rejects|refuted|refutes)\s+'
        r'(?:(?:the|its|their|own|our)\s+)*(?:involvement|responsibility|allegations|accusations)\b', re.I)

    # ── СИМЕТРИЧНА ЕВРИСТИКА: сутність причетна/звинувачена + сама цитується ─
    # Дієслова/конструкції, що роблять названу поруч сутність суб'єктом
    # звинувачення, причетності чи заперечення — незалежно від того, хто
    # саме названий. Працює однаково на "Кремль звинувачують у..." і
    # "Держдепартамент США звинувачують у...".
    ACCUSATION_OR_DENIAL_UK = [
        r'звинувачу\w+', r'звинувачен\w+\s+(у|в)', r'відповідальн\w+\s+за',
        r'причетн\w+\s+до', r'заперечу\w+\s+(причетність|звинувачення|провину)',
        r'спростову\w+\s+(звинувачення|заяви)', r'відкида\w+\s+звинувачення',
        r'напад\w*\s+.{1,20}\s+на', r'винн\w+\s+у',
    ]
    ACCUSATION_OR_DENIAL_EN = [
        r'accus\w+\s+of', r'blam\w+\s+for', r'responsible\s+for',
        r'involve\w*\s+in', r'den(?:y|ies|ied)\s+(?:involvement|responsibility|the\s+allegations)',
        r'reject\w*\s+(?:the\s+)?accusations', r'attack\s+(?:by|on)',
    ]

    # Груба евристика "іменованої сутності" — послідовність слів з великої
    # літери (включно з абревіатурами й багатослівними назвами на кшталт
    # "Держдепартамент США", "White House", "State Duma"). Не NER, тому
    # матиме і хибні спрацювання (початок речення), і пропуски — але це
    # симетрично криве в обидва боки, а не вибірково під один список країн.
    _ENTITY_NEAR_UK = re.compile(
        r'[А-ЯІЇЄA-Z][а-яіїєʼ\'\-a-zA-ZА-ЯІЇЄ]*(?:\s+[А-ЯІЇЄA-Z][а-яіїєʼ\'\-a-zA-ZА-ЯІЇЄ]*){0,3}'
    )
    _ENTITY_NEAR_EN = re.compile(r'[A-Z][a-zA-Z\'\-]*(?:\s+[A-Z][a-zA-Z\'\-]*){0,3}')

    def _nearest_entity(self, text: str, start: int, end: int, lang: str, window: int = 45) -> str:
        """Іменована сутність, найближча до збігу за абсолютною відстанню
        символів — незалежно від напрямку. Різні маркери мають різну типову
        граматичну спрямованість ('X accused of' — суб'єкт ПЕРЕД; 'according
        to X' — суб'єкт ПІСЛЯ), тому жорсткий пріоритет напрямку ламається на
        одному з двох класів; відстань — симетричний критерій для обох.
        ВАЖЛИВО: вікно "після" рахується від КІНЦЯ збігу (`end`), не від
        початку — інакше regex захоплює частину самого маркера як "сутність"
        (наприклад, 'According' на початку речення 'According to NATO...')."""
        entity_re = self._ENTITY_NEAR_UK if lang == 'uk' else self._ENTITY_NEAR_EN
        before = text[max(0, start - window):start]
        after  = text[end:end + window]

        # Не перетинаємо межу речення — інакше сутність з ПОПЕРЕДНЬОГО,
        # граматично непов'язаного речення може виявитись ближчою за raw-
        # відстанню символів, ніж справжній суб'єкт у поточному реченні.
        _sent_end = re.compile(r'[.!?]\s')
        _before_boundary = list(_sent_end.finditer(before))
        if _before_boundary:
            before = before[_before_boundary[-1].end():]
        _after_boundary = _sent_end.search(after)
        if _after_boundary:
            after = after[:_after_boundary.start()]

        candidates = []  # (відстань_до_збігу, текст_сутності)
        for m in entity_re.finditer(before):
            cand = m.group(0).strip()
            if len(cand) > 2:
                dist = len(before) - m.end()
                candidates.append((dist, cand))
        for m in entity_re.finditer(after):
            cand = m.group(0).strip()
            if len(cand) > 2:
                dist = m.start()
                candidates.append((dist, cand))

        if not candidates:
            return ''
        candidates.sort(key=lambda x: x[0])
        return candidates[0][1].lower()

    # Загальні іменники, які можуть опинитись з великої літери лише через
    # позицію на початку речення чи фрази — не частина власної назви,
    # навіть якщо граматично стоять поруч із нею ("Компанію Novatek" →
    # мала лишитись тільки "Novatek").
    _GENERIC_LEADING_WORDS_UK = {
        'компанію', 'компанія', 'компанії', 'фірму', 'фірма', 'фірми',
        'організацію', 'організація', 'уряд', 'влада', 'владу',
        'міністерство', 'відомство', 'речника', 'речниця', 'речник',
        'представника', 'представник', 'представниця', 'офіс',
    }
    _GENERIC_LEADING_WORDS_EN = {
        'the', 'a', 'an', 'company', 'firm', 'organization', 'government',
        'ministry', 'spokesperson', 'spokesman', 'spokeswoman',
        'representative', 'office',
    }

    @classmethod
    def _strip_generic_leading_words(cls, candidate: str, lang: str) -> str:
        """Прибирає провідні загальні іменники з багатослівного кандидата.
        'компанію novatek' -> 'novatek'; 'novatek' лишається без змін."""
        stoplist = cls._GENERIC_LEADING_WORDS_UK if lang == 'uk' else cls._GENERIC_LEADING_WORDS_EN
        words = candidate.split()
        while words and words[0].lower() in stoplist:
            words = words[1:]
        return ' '.join(words)

    @staticmethod
    def _normalize_entity(entity: str, prefix_len: int = 6) -> str:
        """Груба нормалізація для порівняння сутностей попри відмінкові форми
        ('Держдепартамент' / 'Держдепартаменту' — та сама сутність, різний
        відмінок). Без повного морфологічного аналізатора обрізаємо кожне
        слово до префікса — українські закінчення відмінків здебільшого
        короткі (1-3 символи), тому 6-символьний корінь зазвичай лишається
        спільним. Компроміс: короткі різні слова можуть хибно збігтись —
        прийнятно для advisory-сигналу, неприйнятно для остаточного вердикту."""
        return ' '.join(w[:prefix_len] for w in entity.split())

    def _find_self_interested_entities(self, text: str, text_lower: str, lang: str) -> list:
        """Симетрична евристика: сутність, яка одночасно (а) названа суб'єктом
        звинувачення/причетності і (б) сама цитується як джерело — незалежно
        від того, хто це. Заміна фіксованого списку "відомих поганих акторів"
        на структурний патерн, застосовний до будь-якої сторони."""
        accusation_patterns = self.ACCUSATION_OR_DENIAL_UK if lang == 'uk' else self.ACCUSATION_OR_DENIAL_EN
        attribution_markers = self._attr_uk if lang == 'uk' else self._attr_en

        accused_entities = {}   # нормалізована форма -> оригінал
        for pat in accusation_patterns:
            for m in re.finditer(pat, text_lower):
                ent = self._nearest_entity(text, m.start(), m.end(), lang)
                ent = self._strip_generic_leading_words(ent, lang)
                if ent:
                    accused_entities[self._normalize_entity(ent)] = ent

        quoted_entities = {}
        for marker in attribution_markers:
            for m in re.finditer(re.escape(marker), text_lower):
                ent = self._nearest_entity(text, m.start(), m.end(), lang)
                ent = self._strip_generic_leading_words(ent, lang)
                if ent:
                    quoted_entities[self._normalize_entity(ent)] = ent

        shared_keys = set(accused_entities) & set(quoted_entities)
        return sorted({accused_entities[k] for k in shared_keys})



    def _find_scoped_role_sources(self, text: str, lang: str) -> list:
        """A generic role contributes only with a bounded speech attribution
        and explicit evidence of self-interest in that attribution.

        Corporate insiders asserting product safety and named sources
        denying their own involvement remain eligible. A role and a claim
        in separate sentences/contrast clauses cannot combine. For unnamed
        corporate actors use the concrete producer/company relation, not
        an unqualified job title such as "речник".
        """
        is_uk = lang == 'uk'
        role_re = self._ROLE_UK if is_uk else self._ROLE_EN
        verb_re = self._ROLE_VERB_UK if is_uk else self._ROLE_VERB_EN
        producer_re = self._PRODUCER_UK if is_uk else self._PRODUCER_EN
        owner_re = self._PRODUCT_OWNER_UK if is_uk else self._PRODUCT_OWNER_EN
        own_product = self._OWN_PRODUCT_UK if is_uk else self._OWN_PRODUCT_EN
        product = self._PRODUCT_TOPIC_UK if is_uk else self._PRODUCT_TOPIC_EN
        assurance = self._PRODUCT_ASSURANCE_UK if is_uk else self._PRODUCT_ASSURANCE_EN
        denial = self._EXPLICIT_DENIAL_UK if is_uk else self._EXPLICIT_DENIAL_EN
        other_product = self._OTHER_PRODUCT_UK if is_uk else self._OTHER_PRODUCT_EN
        known = self._src_uk if is_uk else self._src_en
        accusation = self.ACCUSATION_OR_DENIAL_UK if is_uk else self.ACCUSATION_OR_DENIAL_EN
        entity_re = self._ENTITY_NEAR_UK if is_uk else self._ENTITY_NEAR_EN
        parties = set()
        sentences = re.split(r'(?<=[.!?…])\s+|\n+', text)
        for i, sentence in enumerate(sentences):
            for role in role_re.finditer(sentence):
                # Stop at an independent clause, not just at a distant
                # attribution marker elsewhere in the paragraph.
                verb = verb_re.search(sentence, role.end(), min(len(sentence), role.end() + 85))
                if not verb:
                    continue
                gap = sentence[role.end():verb.start()]
                if self._ROLE_BOUNDARY.search(gap) or role_re.search(gap):
                    continue
                claim = self._ROLE_BOUNDARY.split(sentence[verb.start():], maxsplit=1)[0]
                prefix = sentence[:role.start()]
                # Only a name next to the role, not a random entity from
                # the quoted statement, can identify whose role this is.
                names = [m.group().lower() for m in entity_re.finditer(gap)]
                if not names:
                    adjacent_names = [m.group().lower() for m in entity_re.finditer(prefix)
                                      if not prefix[m.end():].strip()]
                    names = adjacent_names[-1:]
                name = self._strip_generic_leading_words(names[0], lang) if names else ''
                # Preserve a directly attributed known affiliation even if
                # its grammatical case differs from the lexicon form.
                if is_uk:
                    name = self._INFLECTED_KNOWN_UK.get(name, name)
                if name in known:
                    parties.add(name)
                    continue
                # Lowercase, definite institutional affiliation plus the
                # directly preceding accusation of that party and denial.
                if not name and is_uk and denial.match(claim):
                    aff = self._AFFILIATION_UK.get(gap.strip().casefold())
                    prior = sentences[i - 1].casefold() if i else ''
                    if (aff and re.search(r'\b' + re.escape(aff[:-1]) + r'\w*\b', prior)
                            and any(re.search(pat, prior) for pat in accusation)):
                        parties.add(aff)
                        continue
                # A bare generic title followed by an accusation concerning
                # another actor is not evidence that the speaker is accused.
                # A named source's directly attributed denial is different.
                denial_match = denial.match(claim)
                if name and denial_match:
                    prior = sentences[i - 1].casefold() if i else ''
                    own_denial = bool(re.search(
                        r'\b(?:свою|власну|свої|власні|its|their|own|our)\b',
                        denial_match.group(), re.I))
                    prior_accused = bool(re.search(
                        r'\b' + re.escape(self._normalize_entity(name)) + r'\w*\b', prior)
                        and any(re.search(pat, prior) for pat in accusation))
                    rest = claim[denial_match.end():]
                    # Require an attributed denial of own involvement, not
                    # an immediately named third-party's involvement.
                    third_party = re.match(
                        r'^\s*(?:(?:of|by)\s+)?([A-ZА-ЯІЇЄ][^\W\d_]+)\b', rest)
                    if ((own_denial or prior_accused)
                            and (not third_party or third_party.group(1).casefold() == name)):
                        parties.add(name)
                        continue
                # A manufacturer's attribution establishes a producer-
                # product relation absent another owner. A spokesperson's
                # affiliation alone does not; explicit own-product wording
                # must connect that specific entity to the assurance.
                producer = bool(producer_re.fullmatch(role.group()))
                self_claim = bool(name and own_product.search(claim))
                other_owner = any(m.group(1).casefold() != name for m in owner_re.finditer(claim))
                if ((producer or self_claim) and product.search(claim)
                        and assurance.search(claim) and not other_product.search(claim)
                        and not other_owner):
                    parties.add(name or ('виробник/компанія (власний продукт)' if is_uk
                                         else 'manufacturer/company (own product)'))
        return sorted(parties)

    # Маркери що перетворюють думку на факт (відсутність яких = проблема)
    ATTRIBUTION_MARKERS_UK = [
        'на думку', 'за словами', 'за твердженням', 'як заявив',
        'як стверджує', 'на переконання', 'як вважає', 'на погляд',
        'за оцінкою', 'як повідомив', 'посилаючись на', 'цитує',
        'за версією', 'на його думку', 'на її думку', 'повідомляє',
        # v30.4.2: стандартні укр. форми атрибуції, яких не було в списку. Стаття з 12 посиланнями
        # («За даними…», «Джерело: Levada Center», «ВЦИОМ повідомляв…») мала лише 1 маркер →
        # «низька щільність маркерів» → WEAK_ATTRIBUTION (8–12.11.2026).
        'за даними', 'згідно з', 'за інформацією', 'за результатами', 'джерело:',
        'повідомляв', 'повідомили', 'повідомлялося', 'опублікував', 'оприлюднив',
        'нібито', 'заяв',  # "нібито" — найпоширеніший укр. маркер дистанціювання;
        # "заяв" — стем, що покриває "заявив/заявила/заявили/заявляє" без "як" спереду
        # (голе "Х заявив, що Y" — типова атрибуція, не менш валідна за "як заявив")
    ]
    ATTRIBUTION_MARKERS_EN = [
        'according to', 'as stated by', 'as claimed by', 'in the view of',
        'in the opinion of', 'as argued by', 'as reported by', 'citing',
        'sources say', 'he said', 'she said', 'they said',
    ]
    # 'per' потребує word-boundary matching (substring 'in' ловить його
    # всередині 'experiment', 'reported', 'period' тощо) — окремий regex-набір
    ATTRIBUTION_MARKERS_REGEX_EN = [
        r'\bper\b',
    ]

    # Сильні фактичні конструкції — ознака відмивання
    FACT_FRAMING_UK = [
        r'\b(право|закон|система|порядок)\s+(припинив|перестав|зник|більше не існує|фактично не існує)',
        r'\bфактично (припинив|перестав|не існує|зник)',
        r'\bде-факто (не існує|припинив|зник)',
        r'\b(світ|країна|економіка)\s+(опинився|перейшла|втратила)',
        r'\bнасправді (вже|більше|фактично)',
        r'\bправовий вакуум',
        r'\bкінець (міжнародного|світового|правового)',
    ]
    FACT_FRAMING_EN = [
        # Systemic collapse framing
        r'\b(law|order|system)\s+(no longer exists|ceased to exist|is dead|has collapsed)',
        r'\bde facto (no longer|ceased|gone)',
        r'\b(world|country|economy)\s+(finds itself|has lost|collapsed)',
        r'\blegal vacuum',
        r'\bend of (international|world|legal)',
        # Corporate safety laundering
        r'\b(product|drug|vaccine|treatment)\s+is\s+(completely\s+)?(safe|effective|proven)',
        r'\b(meets|exceeds)\s+all\s+(safety|regulatory|quality)\s+standards',
        r'\bno (side effects|risks|dangers|concerns)',
        r'\b(fully|thoroughly|extensively)\s+(tested|vetted|approved)',
        r'\b(our|the)\s+(research|data|studies)\s+(show|confirm|prove)',
        # Political self-serving absolutes
        r'\b(we have|there is)\s+no (choice|option|alternative)\s+but to',
        r'\b(forced|compelled|had no choice)\s+to\s+(respond|attack|retaliate)',
        r'\b(provoked|started|initiated)\s+by\s+(them|ukraine|the west|nato)',
        r'\b(justified|legitimate|necessary)\s+(response|action|strike)',
    ]

    # Заголовкові патерни без атрибуції — EN
    HEADLINE_NO_ATTRIBUTION_EN = [
        r'^[A-Z][^:"]{10,}(has collapsed|no longer exists|is dead|is over)',
        r'^(Russia|Iran|China|Hamas):\s',
        r'^[A-Z][^:"]{5,}(forced to|had no choice|provoked)',
        r'^(Mystery|Shocking|Explosive)\b',
    ]

    # Заголовкові патерни без атрибуції — UK
    HEADLINE_NO_ATTRIBUTION_UK = [
        r'^[А-ЯІЇЄ][^:«»"\']{10,}(припинив|зник|колапс|криза|кінець|вакуум)',
        r'^У (кремлі|москві|пекіні|тегерані).{0,20}(заявили|повідомили|стверджують)',
    ]

    def __init__(self):
        self._attr_uk = [p.lower() for p in self.ATTRIBUTION_MARKERS_UK]
        self._attr_en = [p.lower() for p in self.ATTRIBUTION_MARKERS_EN]
        self._src_uk  = [s.lower() for s in self.CONFLICT_SOURCES_UK]
        self._src_en  = [s.lower() for s in self.CONFLICT_SOURCES_EN]

    def _detect_lang(self, text: str) -> str:
        uk_chars = len(re.findall(r'[іїєІЇЄ]', text))
        # Threshold пропорційний довжині — для коротких текстів достатньо 2 символів
        threshold = max(2, min(5, len(text) // 200))
        return 'uk' if uk_chars >= threshold else 'en'

    def _count_attr_markers(self, text_lower: str, lang: str) -> int:
        """Рахує маркери атрибуції. EN-маркери типу 'per' перевіряються
        через \\b-regex, а не substring-check, щоб не ловитись усередині
        'experiment', 'reported', 'period' тощо."""
        markers = self._attr_uk if lang == 'uk' else self._attr_en
        count = sum(1 for m in markers if m in text_lower)
        if lang == 'en':
            count += sum(1 for p in self.ATTRIBUTION_MARKERS_REGEX_EN
                        if re.search(p, text_lower))
        return count

    def analyze(self, text: str) -> LaunderedClaimResult:
        result = LaunderedClaimResult()
        if not text or len(text) < 50:
            return result

        # v30.4.2: рядок «Ключові слова: …, Володимир Путін, …» — метадані, а не цитоване джерело.
        # Єдина згадка «Путін» у такому рядку давала Signal 1 («джерело — сторона конфлікту»)
        # і хибне «Текст цитує сторону активного конфлікту» в UI.
        text = re.sub(r'(?i)(ключові слова|keywords|теги|tags)\s*:[^.]*\.', ' ', text)

        text_lower = text.lower()
        lang = self._detect_lang(text)
        signals = []
        score = 0.0

        # ── СИГНАЛ 1: Джерело є стороною конфлікту ───────────────────────────
        # Тепер два незалежні джерела сигналу, об'єднані:
        #  (a) симетрична евристика — сутність одночасно звинувачена/причетна
        #      І сама цитується, незалежно від того, хто це;
        #  (b) відомий список — ловить випадки, де звинувачення мовчазне чи
        #      загальновідоме (наприклад, "Кремль заявив" без explicit
        #      "звинувачують" поруч у цьому ж тексті).
        known_sources = self._src_uk if lang == 'uk' else self._src_en
        found_known = [s for s in known_sources if re.search(r'\b' + re.escape(s) + r'\b', text_lower)]
        found_heuristic = self._find_self_interested_entities(text, text_lower, lang)
        found_scoped_roles = self._find_scoped_role_sources(text, lang)
        found_sources = sorted(set(found_known) | set(found_heuristic) | set(found_scoped_roles))
        if found_sources:
            signals.append(f'Джерело — сторона конфлікту: {", ".join(found_sources[:2])}')
            score += 0.15

        # ── СИГНАЛ 2: Фактичні конструкції без маркування ────────────────────
        fact_patterns = self.FACT_FRAMING_UK if lang == 'uk' else self.FACT_FRAMING_EN
        fact_hits = []
        for pattern in fact_patterns:
            m = re.search(pattern, text_lower)
            if m:
                fact_hits.append(m.group(0)[:40])

        if fact_hits:
            # Перевіряємо чи є атрибуція поруч
            attr_count = self._count_attr_markers(text_lower, lang)

            if attr_count == 0:
                signals.append(f'Фактична конструкція без атрибуції: «{fact_hits[0]}»')
                score += 0.20
            elif attr_count < len(fact_hits):
                signals.append(f'Недостатня атрибуція для {len(fact_hits)} тверджень')
                score += 0.10

        # ── СИГНАЛ 3: Низька щільність маркерів думки ────────────────────────
        attr_density = self._count_attr_markers(text_lower, lang)
        words = len(text.split())

        # Якщо джерело є стороною, але маркерів мало
        if found_sources and attr_density < 2 and words > 100:
            signals.append('Низька щільність маркерів думки при зацікавленому джерелі')
            score += 0.10

        # ── СИГНАЛ 4: Заголовок без лапок ────────────────────────────────────
        first_line = text.split('\n')[0][:200]
        headline_patterns = (self.HEADLINE_NO_ATTRIBUTION_UK
                             if lang == 'uk'
                             else self.HEADLINE_NO_ATTRIBUTION_EN)
        for pat in headline_patterns:
            if re.search(pat, first_line):
                no_quotes = ('«' not in first_line and '"' not in first_line
                             and "'" not in first_line and '"' not in first_line)
                if no_quotes:
                    signals.append('Заголовок відтворює твердження без лапок/атрибуції')
                    score += 0.10
                break

        # ── СИГНАЛ 5: Корпоративне/державне відмивання ───────────────────────
        # Якщо джерело є стороною І використовує абсолютні фактичні конструкції
        if found_sources and fact_hits:
            absolute_patterns = [
                r'\b(completely|absolutely|totally|entirely)\s+(safe|effective|proven)\b',
                r'\b(no|zero)\s+(risk|danger|side effect)\b',
                r'\b(forced|had no choice|no alternative)\b',
                r'\b(provoked|started|initiated)\s+by\b',
            ]
            absolute_hits = sum(1 for p in absolute_patterns
                                if re.search(p, text_lower, re.IGNORECASE))
            if absolute_hits >= 1:
                signals.append('Абсолютні твердження від зацікавленої сторони')
                score += 0.15

        # ── ПІДСУМОК ──────────────────────────────────────────────────────────
        score = min(score, 0.70)  # cap

        if score >= 0.35:
            verdict = 'LAUNDERED_CLAIM'
            explanation = (
                'Заява зацікавленої сторони подається як факт про реальність. '
                'Читач отримує позицію однієї сторони конфлікту як об\'єктивний опис дійсності.'
            )
            result.is_flagged = True
        elif score >= 0.20:
            verdict = 'WEAK_ATTRIBUTION'
            explanation = (
                'Недостатнє маркування джерела твердження. '
                'Межа між фактом і позицією розмита.'
            )
            result.is_flagged = True
        else:
            verdict = 'CLEAN'
            explanation = ''

        result.score      = round(score, 3)
        result.verdict    = verdict
        result.signals    = signals
        result.explanation = explanation
        result.conflict_sources = found_sources
        return result
