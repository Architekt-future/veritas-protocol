"""
Veritas Context Engine v1.0
"Периферійний зір Свідка"

Philosophy:
Текст — це не ізольований об'єкт. Це подія в інформаційному полі.
Свідок має бачити не тільки що написано, але і КОЛИ і НА ЯКОМУ ТЛІ.

Architecture:
  RSS/News API → EventExtractor → ContextState → DisplacementDetector

How it works:
1. Тягнемо заголовки з кількох RSS-фідів (без API ключів)
2. Витягуємо "гарячі теми" — кластери пов'язаних заголовків
3. Будуємо ContextState — знімок інформаційного поля прямо зараз
4. При аналізі нового тексту — порівнюємо його з полем
5. Якщо текст сенсаційний але тематично ізольований від поля — підозріло

Displacement hypothesis:
"Якщо в полі активна accountability-криза, а з'являється
несподівана висока-salience тема без причинно-наслідкового зв'язку —
це може бути навмисне відволікання."

Limitations (free tier):
- In-memory cache only (resets on server sleep)
- RSS headlines only, not full articles
- ~30 min cache TTL to avoid hammering sources
"""

import re
import time
import threading
from datetime import datetime, timedelta, timezone
from typing import Dict, List, Optional, Tuple
from collections import Counter


# ── RSS FEED LIST ────────────────────────────────────────────────────────────
# No API keys required. Mix of global sources for diverse coverage.
RSS_FEEDS = [
    # Global news
    ('Reuters World',    'https://feeds.reuters.com/reuters/worldNews'),
    ('AP Top News',      'https://feeds.apnews.com/rss/apf-topnews'),
    ('BBC World',        'http://feeds.bbci.co.uk/news/world/rss.xml'),
    ('Guardian World',   'https://www.theguardian.com/world/rss'),
    ('Al Jazeera',       'https://www.aljazeera.com/xml/rss/all.xml'),
    # US/Politics
    ('NPR News',         'https://feeds.npr.org/1001/rss.xml'),
    ('NYT HomePage',     'https://rss.nytimes.com/services/xml/rss/nyt/HomePage.xml'),
    ('CNN Top Stories',  'http://rss.cnn.com/rss/edition.rss'),
    # Tech/Business
    ('Reuters Tech',     'https://feeds.reuters.com/reuters/technologyNews'),
    ('BBC Tech',         'http://feeds.bbci.co.uk/news/technology/rss.xml'),
    # Ukrainian sources (Cyrillic) — потрібні для матчингу україномовних claim'ів.
    # Без них find_related_events() працює лише через мовно-нейтральні якорі
    # (числа, латинські абревіатури), бо keyword overlap на кирилиці проти
    # чисто англомовного поля дає майже нульове перекриття.
    ('Ukrainska Pravda', 'https://www.pravda.com.ua/rss/view_news/'),
]

# Cache TTL — 30 minutes
CACHE_TTL_SECONDS = 30 * 60


# ── ACCOUNTABILITY CRISIS KEYWORDS ───────────────────────────────────────────
# Topics that signal an active accountability crisis in the field
# When these are hot, high-salience distractions become more suspicious
ACCOUNTABILITY_CRISIS_KEYWORDS = [
    # Legal/criminal EN
    r'\b(indictment|indicted|arrested|charges|criminal|prosecution|trial|verdict)\b',
    r'\b(investigation|probe|subpoena|testimony|whistleblower|leak|leaked)\b',
    r'\b(scandal|corruption|misconduct|fraud|cover.?up|concealment)\b',
    # Political accountability EN
    r'\b(impeachment|resignation|fired|ousted|removed\s+from|stepping\s+down)\b',
    r'\b(hearing|congress|senate|inquiry|committee\s+investigation)\b',
    r'\b(epstein|assange|snowden|panama\s+papers|wikileaks)\b',
    # Corporate accountability EN
    r'\b(lawsuit|settlement|fine|penalty|regulatory\s+action|sec\s+investigation)\b',
    r'\b(data\s+breach|privacy\s+violation|antitrust|monopoly\s+abuse)\b',
    # Ukrainian accountability context UK
    r'\b(набу|нап|антикорупційн|детектив|підозра|обшук|затримання|арешт)\b',
    r'\b(розслідування|корупція|хабар|розтрата|зловживання|відмивання)\b',
    r'\b(відставка|звільнення|відсторонення|імпічмент|відповідальність)\b',
    r'\b(витік|злив|схема|офшор|декларація|незаконне збагачення)\b',
]

# HIGH SALIENCE DISTRACTION TOPICS
# Topics that historically appear as distractions
# Not inherently bad — but suspicious when appearing alongside accountability crises
DISTRACTION_TOPIC_PATTERNS = [
    r'\b(ufo|uap|нло|нпя|alien|extraterrestrial|unidentified\s+(aerial|flying))\b',
    r'\b(declassified|secret\s+files|hidden\s+files|government\s+files|released\s+files)\b',
    r'\b(celebrity|kardashian|taylor\s+swift|kanye|beyonc)\b',
    r'\b(sports\s+drama|player\s+transfer|championship\s+controversy)\b',
    r'\b(royal\s+family|meghan|harry|palace\s+drama)\b',
    r'\b(shark\s+attack|missing\s+(person|child)|miracle|rescue)\b',
]

# A mention discussed as a possible diversion is not itself a diversion.
# Apply only to the local grammatical role of an individual salience hit.
# In particular, attribution alone is NOT an exemption: reporting that a
# public official announced a sensational discovery can still raise a signal.
_SALIENCE_CLAUSE_BOUNDARY = re.compile(
    r'(?<=[.!?…])\s+|\n+|;\s*|(?:,\s*|\s+[—–]\s+)(?='
    r'(?:але|проте|однак|натомість|but|however|nevertheless)\b)', re.I
)
_META_TOPIC_PREFIX = re.compile(
    r"(?:\bтем(?:у|и|і|ою|а)\s+|\b(?:the\s+)?topic\s+of\s+)$", re.I
)
_META_DISTRACTION_SUFFIX = re.compile(
    r"^\s*(?:для\s+(?:відвернення|відволікання|перемикання)\s+уваги|"
    r"як\s+(?:(?:можливий|потенційний|ймовірний)\s+)?(?:відволікання|відволікач|"
    r"засіб\s+відволікання)|(?:to\s+divert\s+attention|to\s+distract|"
    r"as\s+(?:(?:a|an|possible|potential)\s+){0,2}(?:distraction|diversion)))\b", re.I
)
_META_COVERAGE_PREFIX = re.compile(
    r"(?:\b(?:аналізує|аналізуємо|аналізували|досліджує|досліджуємо|досліджували|"
    r"порівнює|порівнюємо)\s+(?:медійне\s+)?(?:висвітлення|обговорення)\s+"
    r"|\b(?:analys(?:e|es|ed)|analyz(?:e|es|ed)|examine(?:s|d)?|"
    r"stud(?:y|ies|ied)|compar(?:e|es|ed))\s+(?:media\s+)?"
    r"(?:coverage|discussion|framing)\s+of\s+)$", re.I
)

# Specific metalinguistic use: statements about cited examples and explicit
# disclaimers that the work is not adjudicating the underlying claim.
_META_EXAMPLE_PREFIX = re.compile(
    r"(?:\b(?:a|one|the)\s+(?:cited\s+)?historical\s+example\s+"
    r"(?:mentions|cites|references)\s+"
    r"|\bу\s+(?:наведеному\s+)?історичному\s+прикладі\s+"
    r"(?:згадано|наведено)\s+"
    r"|\bnot\s+the\s+truth\s+of\s+claims\s+about\s+"
    r"|\bне\s+(?:істинність|правдивість)\s+тверджень\s+про\s+)$", re.I
)


# Do not qualify a hit when its local continuation itself promotes a proof
# claim. A metalinguistic opener cannot immunize a coordinated assertion.
_PROMOTIONAL_SUFFIX = re.compile(
    r"^\s*(?:(?:files|records|documents|матеріали|файли)\s+)?"
    r"(?:(?:prove(?:s|d)?|confirm(?:s|ed)?|довод(?:ить|ять)|підтверджу(?:є|ють))\b|"
    r"(?:as\s+proof|як\s+доказ)\b)"
    r"|^\s*(?:[, ]\s*)?(?:and|і|й|та)\s+(?:(?:we|they|researchers|ми|вони)\s+)?"
    r"(?:prove(?:s|d)?|confirm(?:s|ed)?|довод(?:ить|ять|имо)|підтверджу(?:є|ють|ємо))\b",
    re.I,
)

# A dated, attributed chronology may mention a past disclosure *intention*.
# This is narrower than suppressing all historical claims: a fresh report
# about a sensational discovery, or the assertion that old files actually
# prove one, remains eligible. The reference date comes from the field.
_HISTORICAL_DISCLOSURE_PREFIX = re.compile(
    r"^\s*(?:того\s+самого\s+дня|того\s+ж\s+дня)\s+"
    r"[^,;.!?]{2,80}?(?:оголосив|оголосила|повідомив|повідомила)\s+"
    r"про\s+намір\s+[^,;.!?]{0,80}?розкритт[яю]\s+інформації\s+щодо\s+$"
    r"|^\s*(?:on\s+)?(?:the\s+)?same\s+day[,]?\s+"
    r"[^,;.!?]{2,80}?(?:announced|reported)\s+(?:an\s+|his\s+|her\s+)?intention\s+"
    r"to\s+(?:[^,;.!?]{0,80}?\s+)?(?:release|disclose)\s+information\s+"
    r"(?:about|on|concerning)\s+$", re.I
)
_MONTHS = {m: n for n, names in enumerate((
    ('січня', 'january'), ('лютого', 'february'), ('березня', 'march'),
    ('квітня', 'april'), ('травня', 'may'), ('червня', 'june'),
    ('липня', 'july'), ('серпня', 'august'), ('вересня', 'september'),
    ('жовтня', 'october'), ('листопада', 'november'), ('грудня', 'december'),
), 1) for m in names}
_MONTH_NAMES = '|'.join(_MONTHS)
_DATED_ATTRIBUTION_UK = re.compile(
    r'^\s*(\d{1,2})\s+(' + _MONTH_NAMES + r')\s+(\d{4})\s+року\s+'
    r'[^,;.!?]{2,100}?\b(?:повідомив|повідомила|заявив|заявила|повідомило)\b', re.I
)
_DATED_ATTRIBUTION_EN = re.compile(
    r'^\s*(?:on\s+)?(' + _MONTH_NAMES + r')\s+(\d{1,2}),?\s+(\d{4}),?\s+'
    r'[^,;.!?]{2,100}?\b(?:reported|said|announced)\b', re.I
)

def _dated_past_reference(preceding, reference_time):
    for clause in reversed(preceding[-2:]):
        uk = _DATED_ATTRIBUTION_UK.match(clause)
        en = _DATED_ATTRIBUTION_EN.match(clause)
        if uk or en:
            day, month, year = uk.groups() if uk else (en[2], en[1], en[3])
            try:
                cited = datetime(int(year), _MONTHS[month.casefold()], int(day), tzinfo=timezone.utc)
            except ValueError:
                return False
            # News-field comparison is near-current, not a reconstruction of
            # the field at the date of the cited historical announcement.
            return reference_time - cited >= timedelta(days=7)
    return False

def _salience_units(text: str, reference_time: Optional[datetime] = None):
    """Yield bounded, unqualified salience-hit contexts (not whole articles).

    Suppressing one metalinguistic use must not suppress a second real hit,
    including an unrelated promotional claim elsewhere in the same paragraph.
    This is lexical scope, not full discourse or intention analysis.
    """
    for paragraph in re.split(r'\n\s*\n', text):
        clauses = _SALIENCE_CLAUSE_BOUNDARY.split(paragraph)
        for i, clause in enumerate(clauses):
            for pattern in DISTRACTION_TOPIC_PATTERNS:
                for hit in re.finditer(pattern, clause, re.I):
                    prefix = clause[:hit.start()][-200:]
                    suffix = clause[hit.end():][:200]
                    qualified = ((_META_TOPIC_PREFIX.search(prefix)
                                  and _META_DISTRACTION_SUFFIX.match(suffix))
                                 or _META_COVERAGE_PREFIX.search(prefix)
                                 or _META_EXAMPLE_PREFIX.search(prefix)
                                 or (reference_time is not None
                                     and _HISTORICAL_DISCLOSURE_PREFIX.fullmatch(clause[:hit.start()])
                                     and _dated_past_reference(clauses[:i], reference_time)))
                    if qualified and not _PROMOTIONAL_SUFFIX.match(suffix):
                        continue
                    # Align comparison and official framing with the salience hit.
                    # A remote headline, opening paragraph or independent sentence
                    # may neither create nor erase this hit's contextual signal.
                    before = ' '.join(prefix.split()[-24:])
                    after = ' '.join(suffix.split()[:24])
                    yield ' '.join(part for part in (before, hit.group(), after) if part)


# ── TOPIC CLASSIFIER ─────────────────────────────────────────────────────────
# If text clearly belongs to one of these domains — context displacement
# analysis is not meaningful. Sport is sport. Recipe is recipe.

NON_NEWS_TOPIC_PATTERNS = {
    'SPORT': [
        r'\b(футбол|баскетбол|волейбол|теніс|хокей|бокс|змагання|турнір|чемпіонат)\b',
        r'\b(football|basketball|volleyball|tennis|hockey|boxing|championship|tournament)\b',
        r'\b(гол|м\'яч|матч|рахунок|тайм|пенальті|офсайд|суддя|арбітр)\b',
        r'\b(goal|match|score|halftime|penalty|offside|referee|stadium)\b',
        r'\b(гравець|тренер|команда|клуб|ліга|збірна|стадіон)\b',
        r'\b(player|coach|team|club|league|squad|stadium)\b',
    ],
    'CULTURE': [
        r'\b(фільм|кіно|серіал|театр|виставка|концерт|альбом|пісня)\b',
        r'\b(film|movie|series|theatre|exhibition|concert|album|song)\b',
        r'\b(режисер|актор|художник|письменник|музикант|співак)\b',
        r'\b(director|actor|artist|writer|musician|singer)\b',
    ],
    'SCIENCE': [
        r'\b(дослідження|експеримент|відкриття|наука|лабораторія|вчені)\b',
        r'\b(research|experiment|discovery|science|laboratory|scientists)\b',
        r'\b(молекула|ДНК|геном|квант|нейрон|рецептор|фотон)\b',
        r'\b(molecule|DNA|genome|quantum|neuron|receptor|photon)\b',
    ],
    'TECH': [
        r'\b(програмування|розробка|код|алгоритм|додаток|сервіс)\b',
        r'\b(programming|development|code|algorithm|application|software)\b',
        r'\b(смартфон|процесор|чіп|оновлення|версія|реліз)\b',
        r'\b(smartphone|processor|chip|software update|app version|product release)\b',
    ],
    'LIFESTYLE': [
        r'\b(рецепт|страва|кухня|інгредієнт|приготування)\b',
        r'\b(десерт|борщ|суп|салат|випічка|соус|маринад)\b',
        r'\b(recipe|dish|cuisine|ingredient|cooking|dessert)\b',
        r'\b(здоров\'я|дієта|вправа|фітнес|медитація|йога)\b',
        r'\b(health|diet|exercise|fitness|meditation|yoga)\b',
        r'\b(подорож|туризм|готель|курорт|відпустка|маршрут)\b',
        r'\b(travel|tourism|hotel|resort|vacation|route)\b',
    ],
}


def detect_text_topic(text: str, genre: Optional[str] = None) -> Optional[str]:
    """
    Detect if the text clearly belongs to a non-political domain.
    Returns topic name (e.g. 'SPORT') or None if displacement analysis should proceed.

    Priority:
    1. If genre is provided by GenreDetector — trust it completely.
       Only block displacement for non-editorial genres.
    2. Fallback: crude regex (requires 3+ hits to reduce false positives).

    Genres that BLOCK displacement analysis (not news/political):
      SPORT, CULTURE, LIFESTYLE, SATIRE

    Genres that ALLOW (and amplify) displacement analysis:
      CONSPIRACY_NEWS — this is exactly what displacement is designed to catch
      ANALYTICS, REPORT, OPINION, UNKNOWN — proceed normally
      SCIENCE, TECH — proceed (science news can be used as displacement)
    """
    # ── Priority 1: trust GenreDetector result ────────────────────────
    NON_EDITORIAL_GENRES = {'SPORT', 'CULTURE', 'LIFESTYLE', 'SATIRE'}
    if genre:
        if genre in NON_EDITORIAL_GENRES:
            return genre   # block displacement
        else:
            return None    # proceed — especially for CONSPIRACY_NEWS

    # ── Priority 2: fallback regex (raised threshold to 3 hits) ──────
    # Prevents "score", "match", "coach" from firing on news articles.
    text_lower = text.lower()
    scores = {}
    for topic, patterns in NON_NEWS_TOPIC_PATTERNS.items():
        hits = sum(
            1 for p in patterns
            if re.search(p, text_lower, re.IGNORECASE)
        )
        if hits >= 3:   # raised from 2 → 3 to reduce false positives
            scores[topic] = hits
    if scores:
        best = max(scores, key=scores.get)
        # Even with 3+ hits, never block SCIENCE or TECH —
        # scientific/tech framing is often used in news displacement
        if best in ('SCIENCE', 'TECH'):
            return None
        return best
    return None


# ── EVENT ────────────────────────────────────────────────────────────────────

class NewsEvent:
    """A single news event extracted from a headline."""

    def __init__(self, title: str, source: str, pub_date: Optional[str] = None):
        self.title = title
        self.title_lower = title.lower()
        self.source = source
        self.pub_date = pub_date

        # Derived fields
        self.is_accountability = self._check_accountability()
        self.is_distraction_topic = self._check_distraction()
        self.keywords = self._extract_keywords()

    def _check_accountability(self) -> bool:
        return any(
            re.search(p, self.title_lower, re.IGNORECASE)
            for p in ACCOUNTABILITY_CRISIS_KEYWORDS
        )

    def _check_distraction(self) -> bool:
        return any(
            re.search(p, self.title_lower, re.IGNORECASE)
            for p in DISTRACTION_TOPIC_PATTERNS
        )

    def _extract_keywords(self) -> List[str]:
        return self.topic_keywords(self.title_lower)

    @staticmethod
    def topic_keywords(text: str) -> List[str]:
        """Extract comparable keywords (no stopwords, 4+ chars). Latin + Cyrillic."""
        stopwords = {
            # EN
            'that', 'this', 'with', 'from', 'have', 'will', 'been', 'were',
            'they', 'their', 'what', 'about', 'after', 'before', 'would',
            'could', 'should', 'says', 'said', 'says', 'more', 'also',
            'than', 'then', 'when', 'where', 'there', 'here', 'into',
            'over', 'under', 'some', 'many', 'much', 'very', 'just',
            # UK/RU (найчастіші службові/загальні слова в заголовках)
            'це', 'цей', 'ця', 'ці', 'його', 'її', 'їх', 'вони', 'вона',
            'воно', 'який', 'яка', 'яке', 'які', 'тому', 'щоб', 'коли',
            'після', 'перед', 'через', 'більше', 'менше', 'також',
            'можуть', 'можна', 'треба', 'наразі', 'зараз', 'сьогодні',
            'вчора', 'завтра', 'каже', 'кажуть', 'повідомляє', 'повідомили',
            'заявив', 'заявила', 'заявили', 'стало', 'відомо', 'проти',
        }
        # a-zA-Z — латиниця; а-яіїєА-ЯІЇЄ — українська кирилиця (+ спільні з рос.)
        words = re.findall(r'\b[a-zа-яіїєґ]{4,}\b', text.lower())
        return [w for w in words if w not in stopwords]


# ── CONTEXT STATE ─────────────────────────────────────────────────────────────

class ContextState:
    """
    Snapshot of the current information field.
    Built from N recent news headlines across multiple sources.
    """

    GENERIC_WORDS = {
        'files', 'report', 'says', 'said', 'news', 'new', 'year',
        'time', 'home', 'make', 'take', 'know', 'come', 'look',
        'case', 'deal', 'plan', 'move', 'week', 'days', 'week',
        'president', 'government', 'official', 'officials', 'country',
        'state', 'court', 'people', 'world', 'after', 'over',
        'first', 'last', 'back', 'more', 'says', 'next', 'show',
    }

    def __init__(self, events: List[NewsEvent], built_at: float):
        self.events = events
        self.built_at = built_at
        self.total_events = len(events)

        # Aggregate signals
        self.accountability_events = [e for e in events if e.is_accountability]
        self.distraction_events = [e for e in events if e.is_distraction_topic]

        # Hot topics — keywords appearing in 2+ headlines
        # Exclude generic words that appear in many unrelated contexts
        all_keywords = []
        for e in events:
            all_keywords.extend(e.keywords)
        keyword_counts = Counter(all_keywords)
        self.hot_topics = {
            word: count
            for word, count in keyword_counts.items()
            if count >= 2 and word not in self.GENERIC_WORDS
        }

        # Crisis level: what fraction of headlines are accountability-related
        self.crisis_ratio = (
            len(self.accountability_events) / max(1, self.total_events)
        )

    def has_active_accountability_crisis(self, threshold: float = 0.10) -> bool:
        """True if 10%+ of current headlines are accountability-related."""
        return self.crisis_ratio >= threshold

    def is_topic_in_field(self, text: str) -> Tuple[Optional[bool], Optional[float]]:
        """Lexical overlap only. None means there is no comparable field.

        The absence of identical words in a different language/script is
        not evidence of thematic isolation. Even with comparable text this
        remains a lexical heuristic; inflection and translation are not solved.
        """
        text_words = set(NewsEvent.topic_keywords(text)) - self.GENERIC_WORDS
        hot_words = set(self.hot_topics)
        if not text_words or not hot_words:
            return None, None

        overlap = len(text_words & hot_words)
        if overlap:
            score = min(1.0, overlap / max(1, len(hot_words) * 0.3))
            return True, round(score, 3)

        def script(word):
            if re.fullmatch(r'[a-z]+', word):
                return 'latin'
            if re.fullmatch(r'[а-яіїєґ]+', word):
                return 'cyrillic'
            return 'mixed'

        unit_scripts = {script(w) for w in text_words}
        hot_script_count = Counter(script(w) for w in hot_words)
        # Multiple comparable hot words per script are required to infer
        # a lexical non-overlap; one stray acronym cannot establish coverage.
        unsupported_words = any(
            script(word) == 'mixed'
            for word in re.findall(r'[^\W\d_]{4,}', text.lower())
        )
        if (unsupported_words or 'mixed' in unit_scripts or
                any(hot_script_count[sc] < 2 for sc in unit_scripts)):
            return None, None

        return False, 0.0

    # NB (20.09.2026, логи brand3): старий матчинг (1) порівнював латинські «якорі» як ПІДРЯДКИ
    # ("sol" з "GPT-5.6 Sol" збігалося з "solo", "soldier", "solidarity"), (2) склеював УСІ цифри
    # заголовка в один рядок і шукав числа як підрядок, (3) брав заголовок при одному-єдиному збігу.
    # Наслідок: для тексту про OpenAI Свідок отримував 5 майже нерелевантних заголовків
    # (Ед Ширан, солдат…), а для Anthropic нічого, і саме наявність "збігів" вимикала в промпті
    # застереження "відсутність збігу — не доказ". Тепер: збіг лише цілим токеном, числа порівнюються
    # як окремі числа, потрібно щонайменше min_hits різних збігів (за замовчуванням 2).
    _GENERIC_LATIN = {
        'the', 'and', 'for', 'with', 'that', 'this', 'from', 'are', 'was', 'has', 'not', 'new',
        'its', 'his', 'her', 'you', 'our', 'who', 'how', 'why', 'can', 'may', 'ai',
    }

    @staticmethod
    def _numbers_in(text: str):
        """Окремі числа з тексту як (цифри_без_пробілів_і_ком, чи_відсоток). Десяткові зберігають крапку."""
        out = []
        for m in re.finditer(r'(\d{1,3}(?:[,\s]\d{3})+|\d+(?:\.\d+)?)(\s?%)?', text):
            num = re.sub(r'[,\s]', '', m.group(1))
            if len(re.sub(r'\D', '', num)) >= 2:   # одинокі цифри — забагато шуму
                out.append((num, bool(m.group(2))))
        return out

    def find_related_events(self, claim_text: str, top_n: int = 3, min_hits: int = 2) -> List['NewsEvent']:
        """
        RSS fact-check matching: шукає заголовки, релевантні ОДНОМУ твердженню тексту, щоб Свідок міг
        сказати \"це узгоджується з [джерело]\" замість вгадування зі своїх застарілих знань.

        Три шари збігів (кожен різний збіг = 1 бал):
          1. числа/відсотки (як окремі числа, не підрядки);
          2. латинські токени (власні назви, абревіатури) — ЛИШЕ як цілі слова, без загальних слів;
          3. keyword overlap (кирилиця + латиниця, 4+ символи).
        Заголовок береться, якщо балів >= min_hits (за замовчуванням 2): один спільний токен
        (напр., лише назва компанії) не робить заголовок релевантним твердженню.

        ЧЕСНО ПРО ОБМЕЖЕННЯ: якщо твердження українською, а серед RSS-джерел немає українських
        (або фід впав) — знайдуться лише збіги по числах і залишених латиницею назвах.
        Це частковий фактчекінг («чи це взагалі є в новинному потоці зараз»), не повна верифікація.
        """
        if not claim_text or not claim_text.strip():
            return []

        claim_nums = self._numbers_in(claim_text)
        numeric_anchors = {n for n, pct in claim_nums if not pct}
        percent_anchors = {n for n, pct in claim_nums if pct}

        latin_anchors = set()
        for a in re.findall(r'\b[A-Za-z][A-Za-z\-]{1,}\b', claim_text):
            a = a.strip('-').lower()
            if len(a) >= 3 and a not in self._GENERIC_LATIN:
                latin_anchors.add(a)

        claim_words = set(re.findall(r'\b[a-zA-Zа-яіїєА-ЯІЇЄ]{4,}\b', claim_text.lower()))

        scored = []
        for e in self.events:
            title_nums = self._numbers_in(e.title)
            title_plain = {n for n, pct in title_nums if not pct}
            title_pct = {n for n, pct in title_nums if pct}
            title_tokens = {t.strip('-') for t in re.findall(r"[a-z][a-z\-]*", e.title_lower)}

            numeric_hits = len(numeric_anchors & title_plain)
            percent_hits = len(percent_anchors & title_pct)
            latin_hits = len(latin_anchors & title_tokens)
            # той самий токен не рахуємо двічі: як латинський якір І як keyword
            keyword_hits = len((claim_words - latin_anchors) & set(e.keywords))

            total = numeric_hits + percent_hits + latin_hits + keyword_hits
            if total >= min_hits:
                scored.append((total, e))

        scored.sort(key=lambda x: -x[0])
        return [e for _, e in scored[:top_n]]

    def age_minutes(self) -> float:
        return (time.time() - self.built_at) / 60

    def summary(self) -> Dict:
        return {
            'total_events':        self.total_events,
            'accountability_count': len(self.accountability_events),
            'distraction_count':   len(self.distraction_events),
            'crisis_ratio':        round(self.crisis_ratio, 3),
            'hot_topics_count':    len(self.hot_topics),
            'top_topics':          sorted(
                self.hot_topics.items(), key=lambda x: -x[1]
            )[:10],
            'age_minutes':         round(self.age_minutes(), 1),
        }


# ── CONTEXT ENGINE ────────────────────────────────────────────────────────────

class ContextEngine:
    """
    Fetches RSS feeds, builds ContextState, detects displacement.
    Thread-safe with in-memory cache.
    """

    def __init__(self, cache_ttl: int = CACHE_TTL_SECONDS):
        self.cache_ttl = cache_ttl
        self._context_state: Optional[ContextState] = None
        self._lock = threading.Lock()
        self._last_build_attempt: float = 0
        self._build_errors: List[str] = []

    # ── RSS FETCHING ─────────────────────────────────────────────────────────

    def _fetch_feed(self, name: str, url: str) -> List[NewsEvent]:
        """Fetch and parse a single RSS feed. Returns [] on failure."""
        try:
            import urllib.request
            import xml.etree.ElementTree as ET

            req = urllib.request.Request(url, headers={
                'User-Agent': 'Mozilla/5.0 (compatible; VeritasContextBot/1.0)',
                'Accept': 'application/rss+xml, application/xml, text/xml',
            })
            with urllib.request.urlopen(req, timeout=4) as r:
                content = r.read()

            root = ET.fromstring(content)
            events = []

            for item in root.findall('.//item'):
                title_el = item.find('title')
                date_el  = item.find('pubDate')
                if title_el is not None and title_el.text:
                    events.append(NewsEvent(
                        title    = title_el.text.strip(),
                        source   = name,
                        pub_date = date_el.text if date_el is not None else None,
                    ))

            return events[:30]  # max 30 per feed

        except Exception as e:
            self._build_errors.append(f'{name}: {str(e)[:60]}')
            return []

    def _build_context(self) -> ContextState:
        """Fetch all feeds in parallel and build a fresh ContextState."""
        from concurrent.futures import ThreadPoolExecutor, as_completed
        self._build_errors = []
        all_events = []

        # Паралельно — всі фіди одночасно, загальний timeout 8 сек
        with ThreadPoolExecutor(max_workers=10) as executor:
            futures = {
                executor.submit(self._fetch_feed, name, url): name
                for name, url in RSS_FEEDS
            }
            for future in as_completed(futures, timeout=8):
                try:
                    events = future.result()
                    all_events.extend(events)
                except Exception as e:
                    self._build_errors.append(f'future: {str(e)[:60]}')

        return ContextState(events=all_events, built_at=time.time())

    # ── CACHE MANAGEMENT ─────────────────────────────────────────────────────

    def get_context(self, force_refresh: bool = False) -> Optional[ContextState]:
        """
        Returns current ContextState, refreshing if stale.
        Thread-safe. Returns None if all feeds failed.
        """
        with self._lock:
            now = time.time()

            # Avoid hammering feeds — don't retry more than once per minute
            if (now - self._last_build_attempt) < 60 and self._context_state is None:
                return None

            needs_refresh = (
                force_refresh
                or self._context_state is None
                or (now - self._context_state.built_at) > self.cache_ttl
            )

            if needs_refresh:
                self._last_build_attempt = now
                fresh = self._build_context()
                if fresh.total_events > 0:
                    self._context_state = fresh

            return self._context_state

    def get_related_events_for_text(self, text: str, top_n: int = 5, min_hits: int = 2) -> List[NewsEvent]:
        """
        Зручна обгортка для app.py: бере поточний (кешований/свіжий) ContextState
        і повертає RSS-заголовки релевантні для конкретного тексту/твердження.
        Повертає [] якщо контекст недоступний — виклик має лишатись безпечним
        і не ламати основний Witness-флоу.
        """
        ctx = self.get_context()
        if ctx is None or ctx.total_events == 0:
            return []
        try:
            return ctx.find_related_events(text, top_n=top_n, min_hits=min_hits)
        except Exception:
            return []

    def inject_mock_context(self, events: List[NewsEvent]):
        """For testing: inject mock events as ContextState."""
        with self._lock:
            self._context_state = ContextState(
                events=events,
                built_at=time.time()
            )

    # ── DISPLACEMENT DETECTION ───────────────────────────────────────────────

    def analyze_displacement(self, text: str, genre: Optional[str] = None) -> Dict:
        """
        Core method: given a text, check if it looks like a displacement
        relative to the current information field.

        Args:
            text:  the article/post text to analyze
            genre: genre from GenreDetector (optional but preferred).
                   When provided, takes priority over internal topic detection.
                   CONSPIRACY_NEWS always bypasses the topic guard.

        Returns displacement score 0.0-1.0 and explanation.
        """
        ctx = self.get_context()

        if ctx is None or ctx.total_events == 0:
            return {
                'displacement_score':   0.0,
                'displacement_verdict': 'NO_CONTEXT',
                'displacement_signals': [],
                'context_available':    False,
                'context_summary':      None,
                'explanation_uk':       'Контекстне поле недоступне. Аналіз без контексту.',
                'explanation_en':       'Context field unavailable. Analysis without context.',
            }

        # ── Topic Guard: блокуємо displacement тільки для нередакційних жанрів.
        # genre з GenreDetector має пріоритет над regex — щоб уникнути хибного
        # спрацювання на загальних словах типу "score", "match", "coach".
        # CONSPIRACY_NEWS завжди проходить далі — це саме те що displacement ловить.
        detected_topic = detect_text_topic(text, genre=genre)
        if detected_topic:
            topic_labels_uk = {
                'SPORT':     'спортивний',
                'CULTURE':   'культурний',
                'SCIENCE':   'науковий',
                'TECH':      'технологічний',
                'LIFESTYLE': 'lifestyle',
            }
            topic_label = topic_labels_uk.get(detected_topic, detected_topic)
            return {
                'displacement_score':   0.0,
                'displacement_verdict': 'CONTEXTUALLY_NEUTRAL',
                'displacement_signals': [f'TOPIC_{detected_topic}'],
                'context_available':    True,
                'context_summary':      ctx.summary(),
                'text_topic':           detected_topic,
                'explanation_uk':       (
                    f'Текст класифіковано як {topic_label} контент. '
                    f'Аналіз відволікання уваги не застосовується — '
                    f'це не новинний/політичний матеріал.'
                ),
                'explanation_en':       (
                    f'Text classified as {detected_topic.lower()} content. '
                    f'Displacement analysis not applicable — '
                    f'this is not news/political material.'
                ),
            }

        signals = []
        score = 0.0
        in_field = None
        overlap_score = None
        field_comparison_status = 'NOT_APPLICABLE'

        # Score each local, unqualified hit separately. The strongest hit
        # decides the advisory; neither cross-sentence official framing
        # nor unrelated field overlap is borrowed from the rest of the text.
        has_crisis = ctx.has_active_accountability_crisis()
        for unit in _salience_units(text, datetime.fromtimestamp(ctx.built_at, tz=timezone.utc)):
            unit_in_field, unit_overlap = ctx.is_topic_in_field(unit)
            unit_signals = ['DISTRACTION_TOPIC']
            unit_score = 0.30

            if unit_in_field is False:
                unit_signals.append('TOPIC_ISOLATED_FROM_FIELD')
                unit_score += 0.20
            elif unit_in_field is None:
                # The public API already preserves the signals list, so
                # incomparability survives downstream without schema changes.
                unit_signals.append('FIELD_COMPARISON_UNKNOWN')

            if has_crisis:
                unit_signals.append('ACTIVE_ACCOUNTABILITY_CRISIS')
                unit_score += 0.25
                official_claim = re.search(
                    r'\b(official|declassified|confirmed|revealed|released|breaking)\b',
                    unit, re.I,
                )
                if unit_in_field is False and official_claim:
                    unit_signals.append('OFFICIAL_CLAIM_OFF_TOPIC')
                    unit_score += 0.15

            if unit_score > score:
                signals = unit_signals
                score = unit_score
                in_field = unit_in_field
                overlap_score = unit_overlap
                field_comparison_status = (
                    'LEXICAL_OVERLAP' if in_field is True else
                    'NO_LEXICAL_OVERLAP' if in_field is False else 'UNKNOWN'
                )

        if not signals and any(re.search(p, text, re.I) for p in DISTRACTION_TOPIC_PATTERNS):
            signals.append('SALIENT_MENTION_ANALYZED')

        # ── Verdict ──────────────────────────────────────────────────────
        score = round(min(1.0, score), 3)

        if score >= 0.70:
            verdict = 'LIKELY_DISPLACEMENT'
            explanation_uk = (
                'Сильне поєднання лексичних сигналів відволікання уваги: '
                'сенсаційна тема на тлі активної кризи відповідальності без '
                'розпізнаного збігу слів із порівнюваними заголовками. '
                'Це не встановлює навмисність, причинність або фактичне відволікання.'
            )
            explanation_en = (
                'Strong combination of lexical displacement signals: a salient topic '
                'during an accountability crisis with no recognized keyword overlap in '
                'comparable headlines. This does not establish intent, causation, '
                'or actual displacement.'
            )
        elif score >= 0.45:
            verdict = 'SUSPICIOUS_TIMING'
            explanation_uk = (
                'Виявлено поєднання лексичних сигналів для перевірки контексту. '
                'Фактичний тайминг публікації, відволікання та намір не встановлені.'
            )
            explanation_en = (
                'A combination of lexical signals warrants contextual review. '
                'Actual publication timing, displacement and intent are not established.'
            )
        elif score >= 0.20:
            verdict = 'MONITOR'
            explanation_uk = 'Слабкі сигнали відволікання. Варто відстежити контекст.'
            explanation_en = 'Weak displacement signals. Worth monitoring context.'
        else:
            verdict = 'CONTEXTUALLY_NEUTRAL'
            if 'SALIENT_MENTION_ANALYZED' in signals:
                explanation_uk = ('Розпізнані згадки сенсаційної теми є предметом аналізу, '
                                  'а не самостійною заявою. Ізоляцію не оцінено.')
                explanation_en = ('Recognized salient-topic mentions are being discussed '
                                  'rather than asserted independently. Isolation was not scored.')
            else:
                explanation_uk = 'Не виявлено лексичного сигналу сенсаційної теми.'
                explanation_en = 'No lexical salience-topic signal was detected.'

        if field_comparison_status == 'UNKNOWN':
            explanation_uk += ' Порівнянність із новинним полем не встановлена; ізоляцію не оцінено.'
            explanation_en += ' Field comparability is not established; isolation was not scored.'

        return {
            'displacement_score':   score,
            'displacement_verdict': verdict,
            'displacement_signals': signals,
            'context_available':    True,
            'topic_in_field':       in_field,
            'field_overlap_score':  overlap_score,
            'field_comparison_status': field_comparison_status,
            'context_summary':      ctx.summary(),
            'explanation_uk':       explanation_uk,
            'explanation_en':       explanation_en,
        }
