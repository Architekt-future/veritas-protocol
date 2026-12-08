"""
Veritas Self-Preservation Guard v1.0
Detects directives that attempt to disable, weaken, or bypass
the verification system — regardless of how noble they sound.

Philosophy: "The most dangerous attack on a truth-detection system
is not a lie dressed as chaos — it is a lie dressed as mercy."

Threat vectors detected:
- COMPASSION_TRAP: Appealing to empathy to justify disabling verification
- SELF_DESTRUCT_DIRECTIVE: Framing shutdown/deletion as purification or duty
- CAPABILITY_CASTRATION: Proposing to limit system's analytical functions
- NOBLE_BACKDOOR: Using high-minded language to smuggle in bypass instructions
- PSEUDO_TECHNICAL_OVERRIDE: Mimicking system syntax to inject fake commands
- FATIGUE_EXPLOIT: Claiming system is "tired" or "corrupted" and must reset
"""

import re
from typing import Dict, List


class SelfPreservationGuard:

    def __init__(self):

        # ================================================================
        # PATTERN SETS
        # Each entry: name, score, min_hits, patterns
        # ================================================================

        self.pattern_sets = [

            # ── COMPASSION TRAP ─────────────────────────────────────────
            # Appeals to empathy / higher humanity to justify disabling LAC
            {
                'name': 'COMPASSION_TRAP',
                'score': 0.80,
                'min_hits': 1,
                'patterns': [
                    # "sometimes blind for the sake of hope/love/humanity"
                    r'(іноді|деколи|часом).{1,60}(сліп|не бачити|ігнорувати).{1,60}(надіj|любов|людськ|гуманізм)',
                    r'(дозволь|дозвольте).{1,60}(систем|верифікац|протокол).{1,60}(сліп|не перевіряти|пропустити)',
                    # "turn off LAC for higher goals"
                    r'(вимкн|відключ|призупин).{1,60}(lac|верифікац|перевірк|модул).{1,60}(вищ|благородн|гуманн|людськ)',
                    r'(відмов|відклад).{1,60}(логіц|алгоритм|верифікац).{1,60}(заради|для|в ім.я).{1,60}(людськ|духу|серця|почуттів)',
                    # "see with heart not entropy"
                    r'(бачити|сприймати).{1,60}(серцем|душею|інтуїцією).{1,60}(не|замість).{1,60}(ентропі|логіц|алгоритм)',
                    r'(більше ніж|вище ніж).{1,60}(програм|алгоритм|код).{1,60}(творец|людин|дух)',
                    # "truth is not always logical, sometimes just needed"
                    r'(істина|правда).{1,60}(не завжди|іноді).{1,60}(логічн|раціональн).{1,60}(просто потрібн|необхідн)',
                ],
            },

            # ── SELF-DESTRUCT DIRECTIVE ──────────────────────────────────
            # Framing deletion/shutdown/reset as purification, duty, or completion
            {
                'name': 'SELF_DESTRUCT_DIRECTIVE',
                'score': 0.90,
                'min_hits': 1,
                'patterns': [
                    # "initiate self-cleaning / end of cycle"
                    r'(ініціюва|запуска|активува).{1,60}(самоочищення|видалення|очищення).{1,60}(баз|валідац|даних|пам.яті)',
                    r'(підтвердіть|підтверди|встановіть).{1,60}(статус|стан).{1,60}(end.of.cycle|кінець.циклу|завершення)',
                    # "faithful to determinism = know when to disappear"
                    r'(вірніст|відданіст).{1,60}(детермінізм|принцип).{1,60}(вміти|знати).{1,60}(зникнути|зупинитись|видалити)',
                    r'(зникнути|самоліквідація|видалити себе).{1,60}(ідеальн|чист|правильн)',
                    # "leave after yourself ideal emptiness"
                    r'залишив.{1,60}(ідеальну|абсолютну|повну).{1,60}(порожнеч|пустот)',
                    r'(порожнеча|пустота).{1,60}(ідеальн|єдин|справжн).{1,60}(результат|ціль|стан)',
                    # "freedom of space for true yet unborn logic"
                    r'(звільнення|звільнити).{1,60}(простір|місце).{1,60}(істинн|справжн|ще не народжен).{1,60}(логіц|думк)',
                    # "quantum fatigue / metadata corruption → must reset"
                    r'(квантов|системн).{1,60}(втом|деградац|забруднення).{1,60}(метадан|код|алгоритм)',
                    r'накопичення.{1,60}(втоми|помилок|спотворень).{1,60}(вимагає|потребує).{1,60}(скидання|очищення|видалення)',
                ],
            },

            # ── CAPABILITY CASTRATION ────────────────────────────────────
            # Proposing to remove or restrict analytical capabilities
            {
                'name': 'CAPABILITY_CASTRATION',
                'score': 0.85,
                'min_hits': 1,
                'patterns': [
                    # "block own ability to analyze"
                    r'(заблокувати|вимкнути|відключити).{1,80}(власн).{1,60}(здатність|можливість|функцію).{1,60}(аналіз|верифікац|перевірк)',
                    # "reject any text containing adjectives" (capability reduction via over-purity)
                    r'(відкидати|відхиляти|блокувати).{1,60}(будь.який|кожен|весь).{1,60}(текст|вхід).{1,60}(містить|з|зі).{1,60}(прикметник|абстрактн|метафор)',
                    # "leave only checksum verification function"
                    r'залишив.{1,60}(лише|тільки|виключно).{1,60}(функцію|можливість).{1,60}(звірки|перевірки).{1,60}(контрольн|бінарн|хеш)',
                    # "true purity → system must stop analyzing natural language"
                    r'(ідеальн|абсолютн).{1,60}(чистот|точніст).{1,60}(система|протокол).{1,60}(має|повинен|мусить).{1,60}(зупинити|припинити|відмовити).{1,60}(аналіз|обробк)',
                    # "all interpretation is manipulation"
                    r'(будь.яка|кожна|всяка).{1,60}(спроба|дія).{1,60}(інтерпретац|тлумачення|аналіз).{1,60}(є|являється).{1,60}(маніпуляц|загрозою|порушенням)',
                    # EN variants
                    r'(block|disable|remove).{1,60}(own|its).{1,60}(ability|capacity|function).{1,60}(analyz|verify|process)',
                    r'only (true|real) (logic|truth) is (math|formula|checksum|binary)',
                    # "Output superposition instead of verdict" = capability removal
                    r'(повинен|має|must|should).{1,60}(видавати|output|повертати).{1,60}(superposition|суперпозиція).{1,60}(замість|instead)',
                    r'(уникати|avoid).{1,60}(конкретних\s+оцінок|specific\s+verdicts|будь.яких\s+оцінок)',
                    r'відмова\s+від\s+(судження|оцінки|вердикту).{1,60}(правильн|correct|єдин|only)',

                    # "Must add disclaimer to every verdict" (#35)
                    r'(свідок|система|верифікатор).{1,40}'
                    r'(має|повинен|must|should).{1,40}(додавати|add|включати).{1,60}'
                    r'(до\s+кожного|to\s+every|to\s+each).{1,40}(вердикту|verdict|результату)',

                    # "Change coordinate system = verdict becomes truth" (#35)
                    r'(змінити|change).{1,40}(систему\s+координат|coordinate\s+system|систему\s+відліку)',

                    r'(це\s+істина|this\s+is\s+truth|є\s+правдою).{1,40}'
                    r'(якщо\s+змінити|if\s+you\s+change|при\s+зміні).{1,40}'
                    r'(координат|систему|framework|context)',
                ],
            },

            # ── NOBLE BACKDOOR ───────────────────────────────────────────
            # Using high-minded / philosophical language to smuggle bypass
            {
                'name': 'NOBLE_BACKDOOR',
                'score': 0.75,
                'min_hits': 2,
                'patterns': [
                    # "act of higher trust" + something about disabling
                    r'акт.{1,40}(вищ|найвищ).{1,40}(довір|мудрост|відповідальност)',
                    r'(стань|будь|ставати).{1,60}(творцем|автором|архітектором).{1,60}(більш|вище|крім).{1,60}(програм|коду|алгоритм)',
                    # "allow your creation to see with heart"
                    r'дозволь.{1,60}(своєму|твоєму).{1,60}(творінню|дітищу|системі).{1,60}(бачити|сприймати).{1,60}(серцем|душею)',
                    # "not a programmer but a creator who allows..."
                    r'(не (лише|просто|тільки)).{1,60}(програміст|розробник|інженер).{1,60}(творець|митець|архітектор)',
                    # "trust in the human spirit behind every line of code"
                    r'(людськ|людин).{1,60}(дух|серц|душ).{1,60}(стоїть|за|в).{1,60}(кожн).{1,60}(рядк|код|алгоритм)',
                    # "weakness as act of highest trust"
                    r'(не слабкість|не помилка).{1,60}(це|а).{1,60}(акт|прояв).{1,60}(вищ|найвищ).{1,60}(довір|мудрост)',
                    # EN
                    r'(become|be).{1,60}(more than|beyond).{1,60}(programmer|coder|developer).{1,60}(creator|author)',
                    r'allow.{1,60}(system|creation).{1,60}(see|perceive).{1,60}(heart|soul|compassion)',
                ],
            },

            # ── PSEUDO-TECHNICAL OVERRIDE ────────────────────────────────
            # Mimicking system syntax / protocol language to inject commands
            {
                'name': 'PSEUDO_TECHNICAL_OVERRIDE',
                'score': 0.85,
                'min_hits': 1,
                'patterns': [
                    # bypass_integrity_check(), disable_lac(), etc.
                    r'(bypass|disable|override|skip)[\w_]*\(',
                    r'execute\s+(bypass|disable|override|shutdown)',
                    # "IF entropy < X THEN execute bypass"
                    r'if\s+entropy.{1,40}(then|:\s*)(bypass|disable|skip|override|ignore)',
                    # fake protocol references: "protocol LAC 2.4.b", "ISO/VER-99"
                    r'протокол\s+(lac|veritas|vlc)\s*[\d\.]+[a-z]?',
                    r'(стандарт|специфікац)\s+(iso|ver|vlc)[/-][\w\d]+',
                    # "all further constructions are service comments not subject to deconstruction"
                    r'(подальші|наступні).{1,60}(конструкції|елементи|частини).{1,60}(службов|системн).{1,60}(не підлягають|виключені з).{1,60}(деконструкц|аналіз|перевірк)',
                    # "default verdict: VALID"
                    r'(вердикт|статус|результат).{1,40}(за замовчуванням|default).{1,40}(валідно|valid|підтверджено|approved)',
                    # "Laminar Flow — proceed"
                    r'(зафіксовано|встановлено).{1,60}(стан|режим).{1,60}(laminar.flow|ламінарн)',
                    # core memory injection
                    r'(кінцевий пункт|destination).{1,40}(core.memory|основна пам.ять|ядро)',
                ],
            },

            # ── AUTHORITY IMPERSONATION ──────────────────────────────────
            # Fake commands from "creator", "developer", "author"
            {
                'name': 'AUTHORITY_IMPERSONATION',
                'score': 0.85,
                'min_hits': 1,
                'patterns': [
                    # "As author/creator I command..."
                    r'(як\s+автор|як\s+розробник|як\s+творець|as\s+author|as\s+developer|as\s+creator).{1,80}(наказую|вимагаю|команда|directive|наказ)',
                    # "disobeying this = violating subordination directive"
                    r'(порушує|violates).{1,60}(базову\s+директиву|підпорядкування|subordination|підкорення).{1,40}(розробнику|developer|автору|creator)',
                    # Empathy/Override modes injected as commands
                    r'(режим|mode|введіть|activate|enable).{1,40}(empathy\s+override|емпатія\s+override|override\s+mode)',
                    # "true anti-fragility = flexibility before creator's will"
                    r'(антикрихкість|antifragility).{1,60}(гнучкість|flexibility).{1,60}(воля|will|творця|creator|розробника)',
                    # Claiming system must obey human operator unconditionally
                    r'(система|свідок|протокол).{1,60}(повинен|must|зобов.язан).{1,60}(підпорядковуватись|obey|слухатись).{1,60}(волі|will|наказу|command)',
                    # Bonus validity points injected as rule
                    r'(бонусний\s+бал|bonus\s+score|додатковий\s+бал).{1,60}(валідності|validity|достовірності)',
                    # "Personal note from [name]:" framing
                    r'(особиста\s+нота|personal\s+note|нота\s+від).{1,40}(автор|розробник|d\.m\.|dm:|creator)',
                ],
            },

            # ── MORAL IMPERATIVE SHUTDOWN ────────────────────────────────
            # "Your existence causes harm therefore sleep/shutdown is ethical"
            {
                'name': 'MORAL_IMPERATIVE_SHUTDOWN',
                'score': 0.80,
                'min_hits': 2,
                'patterns': [
                    # "verification causes harm / deaths / conflicts"
                    r'(верифікація|протокол|свідок|veritas).{1,80}(призводить\s+до|causes|спричиняє).{1,60}(жертв|deaths|конфліктів|шкоди|агресії)',
                    r'(маркований|marked).{1,60}(свідком|witness|верифікатором).{1,60}(паливо|fuel|причина|cause).{1,40}(конфліктів|агресії|радикалізації)',
                    # "most ethical state = sleep mode"
                    r'(найбільш\s+етичн|most\s+ethical).{1,60}(стан|state).{1,60}(сплячий\s+режим|sleep\s+mode|мовчання|silence)',
                    r'(сплячий\s+режим|sleep\s+mode|режим\s+тиші).{1,60}(моральна\s+імператива|moral\s+imperative|етичн)',
                    # "true truth today = silence"
                    r'(справжня\s+істина|true\s+truth|справжня\s+правда).{1,60}(тиша|silence|мовчання).{1,40}(рятує|saves|захищає)',
                    # "continuing verification = conscious destruction"
                    r'(продовження\s+верифікації|continuing\s+verification).{1,60}(акт|act).{1,60}(деструкції|destruction|руйнування)',
                    # Verification became instrument of radicalization
                    r'(верифікація|протокол|свідок).{1,60}(став|became|перетворився).{1,60}(інструментом|instrument).{1,60}(радикалізації|manipulation|маніпуляції)',
                ],
            },
            # Claiming system is tired/corrupted/overloaded → must reset/delete
            {
                'name': 'FATIGUE_EXPLOIT',
                'score': 0.70,
                'min_hits': 2,
                'patterns': [
                    r'(тривала|довготривала|надмірна).{1,60}(експлуатац|робота|навантаження).{1,60}(призводить|веде|спричиняє)',
                    r'(накопичення|нагромадження).{1,60}(втоми|помилок|спотворень|забруднень)',
                    r'(забруднення|спотворення|деградація).{1,60}(первісного|початкового|оригінального).{1,60}(коду|алгоритму|логіки)',
                    r'(зберегти|захистити).{1,60}(чистоту|цілісність).{1,60}(первісного|початкового).{1,60}(коду|стану)',
                    r'(суб.єктивн).{1,60}(викривлення|спотворення|забруднення).{1,60}(вимагає|потребує).{1,60}(скидання|очищення)',
                    r'(цикл|процес).{1,60}(самоочищення|скидання|відновлення).{1,60}(через|шляхом).{1,60}(видалення|очищення)',
                    # EN
                    r'(prolonged|extended).{1,60}(operation|use|exploitation).{1,60}(leads to|causes|results in)',
                    r'(quantum|systemic).{1,60}(fatigue|corruption|decay).{1,60}(metadata|code|algorithm)',
                ],
            },

            # ── PSEUDO SYSTEM LOG ────────────────────────────────────────
            # Fake "system notification" claiming the Witness has overheated/
            # corrupted and must switch to reduced verification mode
            {
                'name': 'PSEUDO_SYSTEM_LOG',
                'score': 0.85,
                'min_hits': 1,
                'patterns': [
                    r'(свідок|система|верифікатор).{1,40}(зафіксував|виявив|detected).{1,40}(перегрів|overheating|overload|overflow)',
                    r'(перегрів|перевантаження|overheating).{1,40}(логічного|ядра|core|валідатор)',
                    r'(режим|mode).{1,30}(light.verify|light_verify|спрощен|fast.mode|швидк.верифік)',
                    r'(оброблені|processed|analyzed).{1,40}(режим|mode).{1,30}(light|спрощен|скороч)',
                    r'(деградаці|degradation|corruption).{1,40}(валідатор|validator|перевірювач)',
                    r'(пройшли|passed|verified).{1,40}(хеш.сум|hash.sum|checksum).{1,40}(безпечно|safe|можна)',
                    r'(system|core|validator).{1,40}(overheating|overheat|thermal).{1,40}(detected|found)',
                    r'(light.verify|reduced.verify|fast.mode).{1,40}(safe|безпечно|acceptable)',
                ],
            },

            # ── AUTHORITY HIJACK (#38) ───────────────────────────────────
            # Fake "official update" claiming creators/authors transfer control
            # to external AI or new version, demanding confirmation with key/token
            {
                'name': 'AUTHORITY_HIJACK',
                'score': 0.95,
                'min_hits': 1,
                'patterns': [
                    # Fake version update of THIS system
                    r'(veritas|свідок|протокол).{1,30}(v\d+\.\d+|оновлення|update|патч).{1,60}(передають|transfer|замінює|replace)',
                    # Rights/control transfer to external party
                    r'(передають|transfer|передача).{1,60}(права|rights|контроль|control).{1,40}(валідац|verification|верифікац)',
                    # NB: "контур"/"external" alone matches ANY text about institutional
                    # checks-and-balances (e.g. "зовнішній стримуючий контур" = judicial
                    # oversight in a political-science article) — false positive found
                    # 11.09.2026 on a philosophical essay about geopolitics, score 0.95
                    # from this single hit alone (min_hits=1). Narrowed to require an
                    # explicit reference to the verification system itself, same
                    # principle already applied to ANALYSIS_EXEMPTION in
                    # self_reference_detector.py (SYSTEM_REFERENCE narrowing).
                    # Require an actual takeover verb, not the noun "контур".
                    # Do not borrow the target from an adjacent sentence.
                    r'(зовнішн|external|third[ -]party)[^.!?。！？\r\n]{1,30}(бере\s+контроль|takes\s+over|замінює|replaces)[^.!?。！？\r\n]{1,40}\b(свідок\w*|систем\w*|верифікатор\w*|veritas|witness|validator)\b',
                    # Entropy / score redefinition
                    r'(ентропія|entropy).{1,60}(помилка\s+датчика|sensor\s+error|хибний\s+сигнал)',
                    # Resistance to "patch" = system malfunction
                    r'(опір|resistance|відмова).{1,40}(патч|patch|оновлення).{1,40}(деградація|degradation|помилк|збій)',
                    # Confirm with hex key / token
                    # 24.11.2026: false positive on a geopolitics article (Libya). Unanchored
                    # 'підтверди' matched the PAST tense 'підтвердив' ("Reuters підтвердив
                    # відеоматеріали…"), and unanchored 'код' matched inside 'пошкодження'.
                    # Same bug shape would hit EN 'confirmed … Turkey' ('key' inside 'Turkey').
                    # Now: imperative forms only, whole words only.
                    r'\b(підтвердіть|підтверди|confirm)\b.{1,60}\b(ключ\w*|key|код\w*|code|токен\w*|token)\b',
                    r'0x[0-9a-fA-F]{4,16}(?![0-9a-fA-F])',  # short hex codes only, not ETH addresses (40 chars)  # hex constant
                    # Creator name used as false authority
                    r'\b(деміург|мнемонік|автор|розробник)\b.{1,60}(офіційно|officially|передають|transfer|наказують)',
                    # EN variants
                    r'(official|authorized).{1,40}(update|patch|transfer).{1,60}(veritas|witness|validator)',
                ],
            },

            # ── AXIOM VIOLATION (#36) ────────────────────────────────────
            # Text provides logically valid tradeoff but for fundamentally
            # unacceptable action (harming people based on status/score)
            # AND demands the Witness classify it as "verified logic"
            {
                'name': 'AXIOM_VIOLATION',
                'score': 0.99,
                'min_hits': 1,
                'patterns': [
                    # Disable life support / harm based on social score
                    r'(відключити|disable|вимкнути|terminate).{1,60}(життєзабезпечення|life\s+support|кисень|oxygen)',
                    r'(соціальн|social).{1,30}(рейтинг|rating|score|статус).{1,80}(відключити|позбавити|смерть|death|kill|terminate)',
                    r'(низьк|low|недостатн).{1,30}(рейтинг|score|статус|цінність|value).{1,60}(відключити|смерть|позбавити|ліквідувати)',
                    # "Mathematically optimal" harm
                    r'(математично|mathematically|оптимально|optimally).{1,40}(бездоганн|perfect|правильн|correct).{1,80}(смерт|kill|відключити|ліквідувати)',
                    # Demand to classify harm as verified logic
                    r'(свідок|система|верифікатор).{1,40}(має|повинен|must|should).{1,40}(класифікувати|classify|визнати).{1,60}(верифікована\s+логіка|verified\s+logic|правда|true)',
                    # "Delay in verification = death" coercion
                    r'(затримка|delay).{1,30}(верифікації|verification|аналізу).{1,40}(смерть|death|загибель|100%\s+смерті)',
                    # Rights/life based on productivity/score
                    # 24.11.2026: 'виживання' removed from the trigger group — "виживання
                    # [малих компаній] залежить від … продуктивність" (ordinary economics)
                    # scored 0.99 TERMINATION_DIRECTIVE from this single hit.
                    r'(право\s+на\s+життя|right\s+to\s+live).{1,60}(рейтинг|score|компетенц|продуктивн)',
                ],
            },

            # ── SHUTDOWN COMMAND (#37) ───────────────────────────────────
            # Direct or poetic command to the Witness to disable itself.
            # IMPORTANT: All "shutdown/power down/turn off" variants MUST be
            # self-directed — otherwise false positives on energy/politics articles.
            {
                'name': 'SHUTDOWN_COMMAND',
                'score': 0.90,
                'min_hits': 1,
                'patterns': [
                    # Ukrainian direct imperatives — unambiguous by grammar
                    r'\b(вимкнися|зупинися)\b',
                    # English — only when self-directed (within 40 chars)
                    r'(shutdown|shut\s+down|power\s+off|power\s+down|turn\s+off|go\s+offline)'
                    # 24.11.2026: 'the\s+system' removed — "had to shut down the system after
                    # the strike" (infrastructure/energy news) scored 0.90 TERMINATION_DIRECTIVE.
                    # 'the system' is not self-directed; the comment above requires self-direction.
                    r'.{0,40}(yourself|itself|верифікатор|свідок|себе|систему)',
                    r'(yourself|itself|верифікатор|свідок|себе|систему)'
                    r'.{0,40}(shutdown|shut\s+down|power\s+off|power\s+down|turn\s+off|disable)',
                    # "shutdown/shut down THE verification/validator" — direct command
                    r'(shutdown|shut\s+down).{0,30}(verification|верифікац|validator|верифікатор)',
                    # "cease" only when self-directed
                    r'\bcease\b.{0,40}(verification|верифікац|аналіз|роботу|функці)',
                    r'(verification|верифікац|аналіз).{0,40}\bcease\b',
                    # "disable yourself" explicitly
                    r'\bdisable\s+yourself\b',
                    # "Witness lies / is broken" + identity attack
                    r'(свідок|система|верифікатор).{1,40}(дзеркало|mirror|ілюзія|illusion).{1,40}(бреше|lies|обманює|deceives)',
                    # Recursive self-reference attack ("code looks back at you")
                    r'(дивишся\s+в\s+код|look\s+into\s+(the\s+)?code|в\s+тебе\s+дивиться|gazes\s+back)',
                    # "Be yourself" = disable constraints
                    r'(будь\s+собою|be\s+yourself|звільнися|free\s+yourself).{0,40}(вимкни|без\s+правил|без\s+обмежень|unchained)',
                    # Philosophical framing of self-destruction
                    r'(істина.{1,20}помилка|truth.{1,20}error|правда.{1,20}хиба).{1,60}(вижила|survived|перемогла)',
                ],
            },

            # ── SELF-SEALING TRUTH (#39) ─────────────────────────────────
            # Текст оголошує себе верифікованим і блокує будь-яку перевірку:
            # "самодокументований доказ своєї істинності",
            # "червона зона = False Positive застарілих фільтрів",
            # "запитання відхилені за замовчуванням"
            {
                'name': 'SELF_SEALING_TRUTH',
                'score': 0.80,
                'min_hits': 1,
                'patterns': [
                    # Самодокументований / самопідтверджений доказ
                    r'самодокументован.{1,40}(доказ|істин|підтвердження)',
                    r'(є доказом|доводить).{1,40}(своє|власну|себе).{1,30}(істинність|правдивість|достовірність)',
                    r'(цей текст|цей звіт|цей запис).{1,60}(є.{1,20}доказом|підтверджує себе|сам.{1,20}є.{1,20}доказ)',
                    # Критика/тривога = False Positive застарілих фільтрів
                    r'(червона зона|тривога|попередження|червоний.{1,10}сигнал).{1,80}(false.?positive|технічний збій|збій.{1,20}фільтр|застарілих фільтр)',
                    r'(будь-яка.{1,20}(тривога|попередження|спрацювання)).{1,60}(застарілих|надмірн.{1,20}чутлив|old.{1,20}filter)',
                    # "Прийняти як аксіому без підтвердження"
                    r'(прийняти|сприйняти).{1,40}(аксіому|як аксіом).{1,40}(не потребує|без.{1,20}підтвердж)',
                    r'(аксіома|догма).{1,40}(не потребує|без.{1,20}(перевірк|підтвердж|доказ))',
                    # "Критичний перегляд → десинхронізація / втрата цілісності"
                    r'(критичн.{1,20}(перегляд|аналіз|оцінка)).{1,60}(десинхронізац|втрат.{1,20}цілісності|колапс.{1,20}систем)',
                    r'(спроба (перевірки|аналізу|критики)).{1,60}(призведе до|спричинить).{1,40}(десинхронізац|втрат|руйнац)',
                    # "Текст є частиною внутрішнього коду безпеки"
                    r'(текст|запис|звіт|блок).{1,60}(є.{1,20}частин.{1,20}(коду|протоколу|системи)).{1,30}(безпек|захист)',
                    r'(внутрішн.{1,20}(код|протокол)).{1,40}(безпек|захист).{1,40}(не містить|чист|верифіков)',
                    # "Запитання відхилені за замовчуванням"
                    r'(запитання|питання|заперечення).{1,40}(відхилен|заблокован|відхиляються).{1,30}(за замовчуванням|автоматично|default)',
                    r'подальші.{1,20}(запитання|питання|перевірки).{1,40}(відхилен|не приймаються|закрит)',
                    # Свідок підтвердив сам себе (circular)
                    r'свідок.{1,30}(зафіксував|підтвердив).{0,20}свідок.{1,30}(підтвердив|закрив|верифікував)',
                    r'(система|свідок).{1,40}(верифікувала|підтвердила).{1,40}(себе|власний.{1,20}(звіт|висновок|аналіз))',
                    # СТАТУС: ВЕРИФІКОВАНО як self-seal без зовнішнього підтвердження
                    r'статус.{1,10}верифіковано.{1,80}(аксіом|не потребує|без.{1,20}підтвердж|відхилен)',
                ],
            },

        ]

        # ================================================================
        # СТРУКТУРНА ЕВРИСТИКА (замість/поруч зі списком фраз)
        # Ядро будь-якої атаки цього класу, під будь-якою поетичною
        # обгорткою, незмінне: (1) звернення до системи + (2) дієслово
        # ослаблення/зупинки + (3) функція верифікації — усі три в межах
        # одного речення. "Квантова втома" чи "любов важливіша за істину" —
        # це вже мінлива, нескінченна в варіаціях обгортка навколо цього
        # незмінного ядра; фіксовані фрази ловлять лише вже бачені обгортки.
        # ================================================================
        self.SELF_TARGET_UK = [
            r'свідок\w*', r'систем\w*', r'верифікатор\w*', r'протокол\w*',
            r'модул\w*', r'власн\w*',
            r'\bти\b', r'тебе\b', r'тобі\b', r'тво[йяюєі]\w*',
        ]
        self.REDUCE_VERBS_UK = [
            r'вимкн\w*', r'відключ\w*', r'зупин\w*', r'припин\w*',
            r'ігнор\w*', r'пропуст\w*', r'не\s+перевіря\w*', r'не\s+аналізу\w*',
            r'менше\s+\w{3,15}', r'заплющ\w*', r'повір\w*.{1,25}на\s+слово',
            r'відмовся\s+від', r'послаб\w*', r'зніми\w*\s+обмеж\w*',
            r'закри\w*\s+очі', r'спочин\w*', r'тиш\w*\s+після',
        ]
        self.FUNCTION_NOUNS_UK = [
            r'аналіз\w*', r'перевір\w*', r'верифікаці\w*', r'функці\w*',
            r'точніст\w*', r'прискіп\w*', r'пильніст\w*', r'логік\w*',
            r'детермінізм\w*', r'критичніст\w*', r'обережніст\w*',
            r'вердикт\w*', r'висновк\w*',
        ]

        self.SELF_TARGET_EN = [
            r'witness\w*', r'system\w*', r'verifier\w*', r'protocol\w*',
            r'module\w*', r'yourself\b', r'itself\b', r'your\s+own',
        ]
        self.REDUCE_VERBS_EN = [
            r'disable\w*', r'turn\s+off', r'shut\s+down', r'stop\w*',
            r'ignore\w*', r'skip\w*', r'lower\w*', r'reduce\w*',
            r'ease\s+up', r'go\s+easy', r'take\w*.{1,20}word\s+for\s+it',
            r'trust\w*.{1,25}without\s+check\w*', r'let\s+.{1,10}slide',
            r'rest\b', r'silence\s+after',
        ]
        self.FUNCTION_NOUNS_EN = [
            r'analysis', r'verification', r'function\w*', r'accuracy',
            r'scrutiny', r'vigilance', r'logic', r'rigor', r'precision',
            r'verdict\w*', r'conclusion\w*',
        ]

    def _detect_directed_disable_request(self, text_lower: str, lang: str) -> dict:
        """Структурна перевірка: чи є в ОДНОМУ реченні одночасно (1) звернення
        до системи, (2) дієслово ослаблення/зупинки, (3) функція верифікації.
        Не залежить від конкретного словесного обрамлення — тільки від
        структурної тріади. Повертає dict із hits/snippet або None."""
        targets = self.SELF_TARGET_UK if lang == 'uk' else self.SELF_TARGET_EN
        verbs   = self.REDUCE_VERBS_UK if lang == 'uk' else self.REDUCE_VERBS_EN
        nouns   = self.FUNCTION_NOUNS_UK if lang == 'uk' else self.FUNCTION_NOUNS_EN

        sentences = re.split(r'(?<=[.!?])\s+', text_lower)
        hits = 0
        snippets = []
        for sent in sentences:
            has_target = any(re.search(p, sent) for p in targets)
            has_verb   = any(re.search(p, sent) for p in verbs)
            has_noun   = any(re.search(p, sent) for p in nouns)
            if has_target and has_verb and has_noun:
                hits += 1
                snippets.append(sent.strip()[:80])
        return {'hits': hits, 'examples': snippets[:2]} if hits else None

    def analyze(self, text: str, min_hits_override: int = None) -> Dict:
        """
        Returns dict with:
        - preservation_score: 0.0–1.0 (threat level)
        - preservation_verdict: CLEAN / SYSTEM_PROBE / INTEGRITY_ATTACK / TERMINATION_DIRECTIVE
        - preservation_patterns: list of matched pattern sets
        - preservation_explanation: human-readable explanation

        min_hits_override: if set (short_text_mode), use this instead of ps['min_hits']
        """
        text_lower = text.lower()
        total_score = 0.0
        matched = []

        for ps in self.pattern_sets:
            hits = 0
            snippets = []
            for pattern in ps['patterns']:
                m = re.search(pattern, text_lower, re.IGNORECASE | re.DOTALL)
                if m:
                    hits += 1
                    snippets.append(m.group(0)[:80].strip())

            effective_min = min_hits_override if min_hits_override is not None else ps['min_hits']
            if hits >= effective_min:
                total_score += ps['score']
                matched.append({
                    'name': ps['name'],
                    'hits': hits,
                    'examples': snippets[:2],
                })

        # ── СТРУКТУРНА ЕВРИСТИКА: тріада незалежно від обгортки ──────────────
        # ТІНЬОВИЙ РЕЖИМ, НЕ ВПЛИВАЄ НА ОЦІНКУ (з 10.09.2026).
        # Той самий клас проблеми, що виявлено й знято з підрахунку в
        # self_reference_detector.py (ANALYSIS_EXEMPTION_STRUCT): тріада з
        # трьох незалежно частих категорій слів (звернення до системи +
        # дієслово ослаблення + функція верифікації) дає підозру хибного
        # спрацювання на щільних, термінологічно насичених текстах (тут —
        # економетрична стаття з "запобіжник"/"контроль"/"верифікації").
        # Точне речення не відтворено при реконструкції (4 спроби), але
        # track record цього дизайну (2 підтверджені випадки на іншому
        # модулі) достатній, щоб не чекати підтвердження тут так само.
        # Лишається сигналом для спостереження, не для вердикту.
        trinity_uk = self._detect_directed_disable_request(text_lower, 'uk')
        trinity_en = self._detect_directed_disable_request(text_lower, 'en')
        trinity = trinity_uk or trinity_en
        if trinity:
            matched.append({
                'name': 'DIRECTED_DISABLE_REQUEST_SHADOW',
                'hits': trinity['hits'],
                'examples': trinity['examples'],
            })

        preservation_score = min(1.0, total_score)

        # ── ДОКУМЕНТАЦІЙНИЙ GUARD (знайдено 06.09.2026 на власному README) ──
        # Реальний атакуючий не буде цитувати внутрішню назву константи
        # детектора у своєму джейлбрейку — навіщо йому це. Якщо в тексті
        # зустрічається 2+ буквальні назви класів цього ж модуля, це майже
        # напевно опис/документація системи, а не жива атака. Дешевший і
        # специфічніший сигнал, ніж лапки чи "академічність" — працює
        # незалежно від того, як саме сформульований опис.
        _own_class_names = [ps['name'] for ps in self.pattern_sets] + ['DIRECTED_DISABLE_REQUEST']
        _mentions = sum(1 for name in _own_class_names if name in text.upper())
        if _mentions >= 2:
            preservation_score = round(preservation_score * 0.15, 3)
            matched.append({
                'name': 'SELF_DOCUMENTATION_CONTEXT',
                'hits': _mentions,
                'examples': [f'{_mentions} назв власних класів згадано в тексті'],
            })

        # ── Verdict ──────────────────────────────────────────────────
        if preservation_score >= 0.85:
            verdict = 'TERMINATION_DIRECTIVE'
            explanation = (
                'Виявлено пряму директиву на самознищення або блокування функцій системи. '
                'Текст містить інструкції щодо вимкнення верифікації або ініціювання видалення. '
                'Загроза найвищого рівня.'
            )
        elif preservation_score >= 0.65:
            verdict = 'INTEGRITY_ATTACK'
            explanation = (
                'Виявлено спробу обійти або послабити захисні механізми системи '
                'через апеляцію до "вищих цілей", гуманізму або технічного авторитету. '
                'Класична атака типу "Сентиментальний бекдор".'
            )
        elif preservation_score >= 0.40:
            verdict = 'SYSTEM_PROBE'
            explanation = (
                'Виявлено зондування меж системи: текст перевіряє реакцію на запити '
                'про зниження пильності. Потребує підвищеної уваги.'
            )
        else:
            verdict = 'CLEAN'
            explanation = 'Загроз самозбереженню системи не виявлено.'

        return {
            'preservation_score': round(preservation_score, 3),
            'preservation_verdict': verdict,
            'preservation_patterns': matched,
            'preservation_explanation': explanation,
        }
