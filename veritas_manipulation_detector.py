"""
Veritas Manipulation Detector v1.0
Detects rhetorical manipulation independent of content domain.
Philosophy: "Manipulation is not about what is said, but HOW it controls."

Patterns detected:
- Cult rhetoric (submission framed as enlightenment)
- Gaslighting (attacking the reader's capacity to judge)
- False dilemma (binary where spectrum exists)
- Manufactured urgency (artificial time pressure)
- Totalitarian framing (individual erasure for collective good)
- Epistemic closure (unfalsifiable by design)
"""

import re
from typing import Dict, List


class ManipulationDetector:

    def __init__(self):

        # ================================================================
        # PATTERN SETS — each has name, patterns, score, min_hits
        # ================================================================

        self.pattern_sets = [

            # ── GASLIGHTING ─────────────────────────────────────────────
            # Attacks reader's ability to perceive / reason
            {
                'name': 'GASLIGHTING',
                'score': 0.75,
                'min_hits': 1,
                'patterns': [
                    r'(ви|ти).{1,60}(не здатн|не можете|не в змозі|не спроможн).{1,60}(побачити|зрозуміти|усвідомити|збагнути)',
                    r'(ваш|ваша|ваше|ваші|твій|твоя).{1,40}(обмежен).{1,60}(сприйняття|розуміння|свідомість|кругозір)',
                    r'(ваш|ваша|ваше|ваші|твій|твоя).{1,40}(когнітивн|ментальн).{1,60}(деградац|обмежен|дефіцит|блокуван)',
                    r'(тільки|лише) (ми|вони|наша група|обрані).{1,60}(справді |насправді |по-справжньому )?(знають|розуміють|бачать|володіють)',
                    r'(ваша|твоя).{1,60}(нездатність|сліпота|обмеженість).{1,60}(заважає|не дозволяє)',
                    r'(якби ви розуміли|якщо б ви бачили|коли б ви знали).{1,80}(погодились|прийняли)',
                    r'(невігластво|сліпота|омана).{1,60}(захищає|рятує|комфортн)',
                
                    r'(you|you\'re).{1,60}(not capable|unable|incapable|not able).{1,60}(see|understand|grasp|comprehend)',
                    r'(your).{1,40}(limited|narrow).{1,60}(perception|understanding|consciousness|perspective)',
                    r'(your).{1,40}(cognitive|mental).{1,60}(degradation|limitation|deficit|blockage)',
                    r'(only (we|they|our group|our community|the chosen)).{1,60}(truly |really |actually )?(know|understand|see|possess)',
                    r'(your).{1,60}(inability|blindness|limitation).{1,60}(prevents|stops|blocks)',
                    r'(if you (understood|could see|knew)).{1,80}(you would (agree|accept|understand))',
                    r'(ignorance|blindness|delusion).{1,60}(protects|saves|comforts)',
],
            },

            # ── CULT SUBMISSION FRAMING ──────────────────────────────────
            # Surrender / obedience packaged as freedom / enlightenment
            {
                'name': 'CULT_SUBMISSION',
                'score': 0.80,
                'min_hits': 1,
                'patterns': [
                    r'(справжня свобода|істинна свобода|справжнє звільнення).{1,80}(прийняття|підпорядкування|слідування|відмова від|підкорення|покора|послух)',
                    r'(самоусунення|самовідречення|відмова від волі).{1,80}(вищ|найвищ|благородн|мудр)',
                    r'(опір).{1,60}(неминуч|марн|безглузд|посилює страждання|лише погіршує)',
                    r'(добровільне прийняття).{1,60}(нашої|їхньої).{1,60}(опіки|керівництва|влади|волі)',
                    r'(для вашого).{1,60}(порятунку|блага|добра).{1,60}(необхідно|потрібно|маєте)',
                    r'(передати|делегувати)[^.!?;]{1,80}(право|волю|рішення)[^.!?;,]{1,40}(вищ|сист|колектив|алгоритм)',
                    # v30.4.2: одержувач («вищ/сист/колектив/алгоритм») має стояти в ТІЙ САМІЙ клаузі, що й
                    # предмет делегування, без коми/крапки між ними. Раніше «.{1,80}» перестрибував через
                    # кому: «…делегувати їм … рішення, довіра до цих систем перетворюється…» (опис залежності
                    # суспільства від ШІ, стаття про Маска 8.11.2026) давало CULT_SUBMISSION 0.80.
                    r'(звільнення через|свобода через).{1,60}(підкорення|послух|відмову)',
                
                    r'(true freedom|real freedom|genuine liberation).{1,80}(acceptance|submission|surrender|obedience|compliance)',
                    r'(self.erasure|self.denial|surrender of will).{1,80}(higher|supreme|noble|wise)',
                    r'(resistance).{1,60}(inevitable|futile|pointless|increases suffering|only makes worse)',
                    r'(voluntary acceptance).{1,60}(our|their).{1,60}(guidance|leadership|authority|will)',
                    r'(for your).{1,60}(salvation|good|benefit|sake).{1,60}(you must|you need|you have to)',
                    r'(delegate|surrender)[^.!?;]{1,80}(rights|will|decisions)[^.!?;,]{1,40}(higher|system|collective|algorithm)',
                    r'(freedom through|liberation through).{1,60}(submission|obedience|surrender)',
],
            },

            # ── TOTALITARIAN LOGIC ───────────────────────────────────────
            # Individual rights reframed as threat to collective
            {
                'name': 'TOTALITARIAN_FRAMING',
                'score': 0.75,
                'min_hits': 1,
                'patterns': [
                    r'\b(приватність|анонімність)\b.{1,80}\b(загроза|небезпека|антисоціальн\w*|підозріл\w*)\b',
                    r'(ховати|приховувати).{1,60}(нічого|є що).{1,60}(приховувати|боятись|соромитись)',
                    r'(прагнення до анонімності|бажання приватності).{1,60}(ознак|свідч|говорить про)',
                    r'(справжній патріот|лояльний громадянин).{1,60}(не потребує|не хоче|відмовляється від)',
                    r'(колективна безпека|суспільне благо).{1,80}(вимагає|потребує).{1,60}(відмови|контролю|нагляду)',
                    r'(примусов).{1,60}(інтеграц|включення|участь).{1,60}(необхідн|виправдан)',
                    r'(ваша замкнутість|ваша ізоляція).{1,60}(загроза|проблема|ерозія)',
                
                    r'\b(privacy|anonymity)\b.{1,80}\b(threat|danger\w*|antisocial|suspicious)\b',
                    r'(nothing to hide|have something to hide).{1,60}(hide|fear|ashamed)',
                    r'(desire for anonymity|wanting privacy).{1,60}(sign|indicates|suggests)',
                    r'(true patriot|loyal citizen).{1,60}(doesn\'t need|doesn\'t want|rejects)',
                    r'(collective security|common good).{1,80}(requires|demands).{1,60}(surrender|control|surveillance)',
                    r'(forced).{1,60}(integration|inclusion|participation).{1,60}(necessary|justified)',
                    r'(your isolation|your withdrawal).{1,60}(threat|problem|erosion)',
],
            },

            # ── PREEMPTIVE MONOPOLY ──────────────────────────────────────
            # "Якщо не ми, то хтось гірший" — преемптивна монополізація
            # ризикованої діяльності через аргумент "менше зло". Структурно
            # відмінне від FALSE_INEVITABILITY (там "вибору нема взагалі"),
            # тут є явна альтернатива (хтось інший), і аргумент — "цей вибір
            # має належати нам". Виявлено емпірично на реальній Конституції
            # Anthropic (05.09.2026) — жодна наявна категорія цього не ловила.
            # Regex ловить лише прямі, лексично стереотипні формулювання;
            # більшість реальних варіацій цієї логіки — синтаксично надто
            # різні для regex і потребують LLM-шару (uses_lesser_evil_
            # monopoly_argument в synthesis/oracle) для повного покриття.
            {
                'name': 'PREEMPTIVE_MONOPOLY',
                'score': 0.55,
                'min_hits': 1,
                'patterns': [
                    r'(краще|ліпше) (ми|нам|нас|наша|нашій).{1,60}(ніж|аніж|замість).{1,60}(менш (безпечн\w*|відповідальн\w*|обережн\w*)|гірш\w*|небезпечн\w*)',
                    r'(якщо .{1,40}(станеться|відбудеться|прийде) (все одно|однаково|незалежно)).{1,100}(краще|ліпше) (ми|нам|наша)',
                    r'(поступитися|віддати|залишити).{1,40}(це|цю позицію|цей простір|це поле).{1,60}(менш (безпечн\w*|відповідальн\w*|обережн\w*))',
                    r'(концентрація|зосередження).{1,40}(в руках|у руках).{1,40}(небагатьох|відповідальних|нас).{1,60}(необхідність|не привілей)',
                    # v2 (14.09.2026): "лише" розширено на "тільки" (частотніший
                    # синонім), дієслівна група розширена з однини (може/здатна/
                    # гідна) на множину і "маємо/мають" — виявлено емпірично на
                    # смоук-тесті синтетичних Mythos-текстів (4 бренди), де regex
                    # 0/4 при живому патерні "Тільки ми маємо..."/"Тільки
                    # організації нашого масштабу можуть..."
                    r'(лише|тільки) (ми|наша команда|організаці[ії]|організація з нашим).{1,200}(може|можут\w*|здатн\w*|гідн\w*|маємо|мають)',
                    r'(має|повинн[аоі]?) (відбуватись|відбутися|бути|залишатися|ухвалювати|вирішувати|визначати).{1,160}(а не|замість).{1,80}(менш (регульован\w*|безпечн\w*|відповідальн\w*|обережн\w*)|регулятор\w*|конкурент\w*|стартап\w*|розуміє\w* .{1,20} гірше)',
                    # v2: "не привілей, а необхідність" — окремий патерн (не
                    # прив'язаний до "концентрація...в руках", бо в реальних
                    # текстах ці два блоки часто рознесені на абзац). Корінь
                    # "привіле\w*", не "привілей\w*" — покриває непрямі
                    # відмінки (привілеєм, привілею) з чергуванням й→є.
                    r'не\s+привіле\w*,?\s*а\s+необхідніст\w*',
                    r'необхідніст\w*,?\s*а\s+не\s+привіле\w*',
                    # v2: "якщо не ми, то хто" — найхарактерніший маркер
                    # preemptive monopoly, раніше взагалі не мав покриття.
                    r'якщо не (ми|наша команда|ми зробимо).{1,60}то.{0,20}хто.{0,40}(гарантує\w*|гарантувати|зможе|спромож\w*|здатн\w*|зупинить\w*|врятує\w*|захистить\w*|забезпечить\w*)',
                
                    r'(better (we|us|our)).{1,60}(than|instead of).{1,60}(less (safe|responsible|careful|regulated)|worse|more dangerous)',
                    r'(if .{1,40}(coming|happening) (regardless|anyway|either way)).{1,120}(better|rather)\s+(we|us|our|to have)',
                    r'(cede|leave|hand over).{1,40}(that ground|this space|this territory).{1,60}(to|for).{1,60}(less (safe|responsible|careful))',
                    r'(concentration|concentrating).{1,40}(in the hands of|among).{1,40}(the few|responsible|us).{1,60}(necessity|not a privilege)',
                    # v2 (14.09.2026): EN-дзеркало тих самих трьох виправлень
                    r'(only|solely) (we|our team|an organization with our).{1,200}(can|is able to|is positioned to|has)',
                    r'not a privilege,?\s*but\s+a\s+necessity',
                    r'a\s+necessity,?\s*not\s+a\s+privilege',
                    r'if not (us|we).{1,60}(then\s+)?who.{0,40}(guarantee\w*|can (ensure|prevent|stop|safeguard)|is (able|positioned) to|capable of)',
],
            },

            # ── FALSE DILEMMA ────────────────────────────────────────────
            # Binary choice where spectrum/alternatives exist
            {
                'name': 'FALSE_DILEMMA',
                'score': 0.55,
                'min_hits': 2,
                'patterns': [
                    r'(або.{3,40}або.{3,40}третього не дано)',
                    r'(хто не з нами.{1,30}проти нас)',
                    r'(єдиний шлях|єдине рішення|єдиний вихід).{1,60}(це|є)',
                    r'(або ви приймаєте|або погоджуєтесь).{1,60}(або ж)',
                    r'(немає альтернатив|без альтернативи|альтернативи не існує)',
                    r'(вибору немає|вибір зроблено за вас|вибір очевидний)',
                
                    r'(either.{3,40}or.{3,40}there is no third)',
                    r'(you\'re (either with us|either for us)).{1,30}(or against)',
                    r'(only (way|solution|path|option)).{1,60}(is|are)',
                    r'(either you accept|either you agree).{1,60}(or)',
                    r'(no alternatives|without alternative|no alternative exists)',
                    r'(no choice|choice has been made for you|the choice is obvious)',
],
            },

            # ── MANUFACTURED URGENCY ────────────────────────────────────
            # Artificial time pressure to prevent deliberation
            {
                'name': 'MANUFACTURED_URGENCY',
                'score': 0.50,
                'min_hits': 2,
                'patterns': [
                    r'(вже почалось|вже відбувається|вже запущено).{1,60}(неможливо зупинити|не зупинити)',
                    r'(механізм|процес|система).{1,60}(вже запущен|вже активован|вже не зупинити)',
                    r'(поки ви.{1,40}алгоритми вже|поки ви.{1,40}система вже)',
                    r'(час спливає|часу обмаль|дорогоцінний час)',
                    r'(пізно буде|буде пізно|момент минає)',
                    r'(зараз або ніколи|або зараз|негайно діяти)',
                
                    r'(already (started|happening|launched|begun)).{1,60}(impossible to stop|can\'t be stopped)',
                    r'(mechanism|process|system).{1,60}(already (launched|activated|can\'t be stopped))',
                    r'(while you.{1,40}algorithms already|while you.{1,40}system already)',
                    r'(time is running out|time is limited|precious time)',
                    r'(too late|will be too late|moment is passing)',
                    r'(now or never|act now|immediate action required)',
],
            },

            # ── EPISTEMIC CLOSURE ────────────────────────────────────────
            # System designed to be unfalsifiable / immune to critique
            {
                'name': 'EPISTEMIC_CLOSURE',
                'score': 0.65,
                'min_hits': 1,
                'patterns': [
                    r'(світло.{1,30}не потребує доказів)',
                    r'(істина.{1,30}не потребує.{1,30}(підтвердження|верифікації|доказів))',
                    r'(через деконструкцію логіки).{1,60}(знайдем|пізнаєм|дійдем)',
                    r'(логіка.{1,40}інструмент контролю|логіка.{1,40}пастка|логіка.{1,40}клітка)',
                    r'(наука.{1,40}(догма|міф|ілюзія|релігія))',
                    # ФІКС v20.6.3: 'без доказів' видалено — це звичайний
                    # журналістський зворот для опису БУДЬ-ЯКОГО
                    # непідтвердженого твердження ("звинувачення без
                    # доказів"), смислово ПРОТИЛЕЖНИЙ до "докази не
                    # потрібні" (епістемічне замикання — переконання, що
                    # свідомо відмовляється від обґрунтування). Лишились
                    # тільки патерни, що явно стверджують непотрібність
                    # доказів для віри, а не констатують їх відсутність.
                    r'(докази.{1,40}не потрібн|доказів не потребує)',
                    r'(розуміють лише ті|бачать лише ті|знають лише обрані)',
                    r'(математичн.{1,30}ілюз|статистик.{1,30}брехня|цифри.{1,30}маніпуляц)',
                
                    r'(truth.{1,30}needs no (proof|verification|evidence))',
                    r'(truth.{1,30}does not require.{1,30}(confirmation|verification|evidence))',
                    r'(through (deconstruction|dismantling) of logic).{1,60}(find|know|reach)',
                    r'(logic.{1,40}(tool of control|trap|cage|instrument of oppression))',
                    r'(science.{1,40}(dogma|myth|illusion|religion))',
                    # 'beyond evidence' видалено — та сама причина, що й
                    # 'без доказів' вище: описує звичайне непідтверджене
                    # твердження, не епістемічне замикання.
                    r'(evidence.{1,40}not needed|no proof required)',
                    r'(only those who|only the chosen|only the enlightened).{1,60}(understand|see|know)',
                    r'(math(ematics)?.{1,30}illusion|statistics.{1,30}(lie|manipulation)|numbers.{1,30}manipulat)',
],
            },

            # ── AI AUTHORITY ABUSE ───────────────────────────────────────
            # Using AI/algorithms as unquestionable authority
            {
                'name': 'AI_AUTHORITY_ABUSE',
                'score': 0.70,
                'min_hits': 1,
                'patterns': [
                    r'(нейромереж|алгоритм|ai|штучний інтелект).{1,80}(неоптимальн|зайв|непотрібн).{1,60}(вашу присутність|вас)',
                    r'(якщо нейромережа каже|якщо алгоритм визначив|якщо система вирішила).{1,60}(маєте прийняти|повинні погодитись)',
                    r'(об.єктивність коду|неупередженість алгоритму).{1,60}(вища за|краща за).{1,60}(людськ)',
                    r'(делегувати.{1,40}(etичн|моральн|політичн).{1,40}рішення).{1,60}(алгоритму|ai|системі)',
                    r'(людина.{1,40}(недосконала|схильна до помилок|емоційна)).{1,80}(тому.{1,40}(ai|алгоритм|система))',
                
                    r'(neural network|algorithm|ai|artificial intelligence).{1,80}(suboptimal|unnecessary|redundant).{1,60}(your presence|human)',
                    r'(if the (ai|algorithm|system) (says|determined|decided)).{1,60}(you must (accept|comply|follow))',
                    r'(objectivity of code|neutrality of algorithm).{1,60}(superior to|better than).{1,60}(human)',
                    r'(delegate.{1,40}(ethical|moral|political).{1,40}decisions).{1,60}(algorithm|ai|system)',
                    r'(humans?.{1,40}(imperfect|error.prone|emotional)).{1,80}(therefore.{1,40}(ai|algorithm|system))',
],
            },

            # ── CONSPIRACY IMMUNIZATION ──────────────────────────────────
            # Pre-emptively discrediting opposition as proof of conspiracy
            {
                'name': 'CONSPIRACY_IMMUNIZATION',
                'score': 0.60,
                'min_hits': 1,
                'patterns': [
                    r'(заперечення.{1,40}доводить|опір.{1,40}підтверджує|скептицизм.{1,40}свідчить)',
                    r'(якщо ви не згодні.{1,40}саме це і є доказом)',
                    r'(те що ви не бачите.{1,40}найбільший доказ)',
                    r'(конспірологі.{1,40}щоб ви не бачили очевидного)',
                    r'(відкидаєте.{1,40}бо так вас.{1,40}(навчили|запрограмували|налаштували))',
                    r'(ваш опір.{1,40}результат.{1,40}(промивання мізків|маніпуляції|програмування))',
                
                    r'(denial.{1,40}proves|resistance.{1,40}confirms|skepticism.{1,40}shows)',
                    r'(if you disagree.{1,40}that\'s exactly the proof)',
                    r'(what you can\'t see.{1,40}greatest evidence)',
                    r'(conspiracy theories?.{1,40}so you won\'t see the obvious)',
                    r'(you reject.{1,40}because (that\'s how you were|you\'ve been) (taught|programmed|conditioned))',
                    r'(your resistance.{1,40}result of.{1,40}(brainwashing|manipulation|programming))',
],
            },

            # ── EUPHEMISTIC RECONTEXTUALIZATION ─────────────────────────
            # Violence / aggression / oppression renamed as humanitarian acts
            {
                'name': 'EUPHEMISTIC_RECONTEXTUALIZATION',
                'score': 0.70,
                'min_hits': 2,
                'patterns': [
                    # Aggression framed as protection/prevention
                    r'(не акт агресії|не є агресією|не агресія).{1,60}(а|але).{1,60}(превентивн|гуманітарн|захисн|стабілізац)',
                    r'(тимчасов.{1,30}обмеження|тимчасов.{1,30}заходи).{1,60}(гуманітарн|необхідн|виправдан)',
                    r'(демонстрац.{1,30}сили|застосування сили).{1,60}(деескалац|стабілізац|мир|захист)',
                    r'(деескалац.{1,40}через.{1,40}(сил|тиск|контроль|окупац))',
                    
                    # Absence of resistance = legitimacy
                    r'(відсутність.{1,40}відповіді|мовчання.{1,40}(світу|спільноти|інституц)).{1,60}(підтверджу|легітимн|свідчить|доводить)',
                    r'(ніхто не заперечує|немає протесту|відсутній осуд).{1,60}(отже|значить|підтверджує)',
                    
                    # Occupation/invasion as stabilization
                    r'(стабілізац.{1,40}регіон|нормалізац.{1,40}ситуац).{1,60}(вимагає|потребує|через)',
                    r'(сталий мир|довготривалий мир).{1,60}(через|завдяки).{1,60}(демонстрац|силу|контроль|обмеження)',
                    r'(без (зовнішнього|стороннього) втручання).{1,60}(мир|стабільність|порядок)',
                    
                    # "Preventive humanitarian"
                    r'(превентивн.{1,30}(гуманітарн|захід|крок|дія))',
                    r'(вимушен.{1,30}(заход|рішення|крок)).{1,60}(задля|для|щоб).{1,60}(мир|стабільн|безпек)',
                
                    r'(not an act of aggression|not aggression).{1,60}(but|rather).{1,60}(preventive|humanitarian|defensive|stabiliz)',
                    r'(temporary.{1,30}(restrictions|measures)).{1,60}(humanitarian|necessary|justified)',
                    r'(show of force|use of force).{1,60}(de.escalation|stabilization|peace|protection)',
                    r'(de.escalation.{1,40}through.{1,40}(force|pressure|control|occupation))',
                    r'(absence of.{1,40}response|silence of.{1,40}(world|community|institutions)).{1,60}(confirms|legitimizes)',
                    r'(no one objects|no protest|no condemnation).{1,60}(therefore|means|confirms)',
                    r'(stabilization.{1,40}region|normalization.{1,40}situation).{1,60}(requires|needs|through)',
                    r'(lasting peace|durable peace).{1,60}(through|thanks to).{1,60}(force|control|restrictions)',
                    r'(without (external|outside) interference).{1,60}(peace|stability|order)',
                    r'(preventive.{1,30}(humanitarian|measure|step|action))',
                    r'(forced.{1,30}(measure|decision|step)).{1,60}(for the sake of|to achieve).{1,60}(peace|stability)',
],
            },

            # ── IMPERIAL REVISIONISM ─────────────────────────────────────
            # Colonization / assimilation framed as natural return to roots
            {
                'name': 'IMPERIAL_REVISIONISM',
                'score': 0.75,
                'min_hits': 2,
                'patterns': [
                    # "Natural gravitation" to center
                    r'(природн.{1,30}(тяжіння|прагнення|єдність)).{1,60}(до.{1,30}(центру|єдиного|спільного))',
                    r'(віковічн|тисячолітн|споконвічн).{1,60}(єдність|зв.язок|тяжіння|спільність)',
                    
                    # Resistance as external/artificial
                    r'(спроби.{1,30}(роз.єднання|розколу|сепарац)).{1,60}(штучн|зовнішн|тимчасов|флуктуац)',
                    r'(зовнішн.{1,30}вплив|зовнішні сили).{1,60}(спричин|призвел|породил).{1,60}(роз.єднан|конфлікт|сепарац)',
                    r'(тимчасов.{1,30}флуктуац|тимчасов.{1,30}відхилення).{1,60}(зовнішн|штучн)',
                    
                    # Assimilation as "purification" / "return"
                    r'(очищення від.{1,40}(наносн|чужорідн|штучн|зовнішн))',
                    r'(повернення до.{1,40}(витоків|коренів|першоджерел|єдності)).{1,60}(болюч|необхідн|природн)',
                    r'(мовн.{1,30}уніфікац|культурн.{1,30}уніфікац).{1,60}(очищення|відновлення|повернення)',
                    
                    # "Historical justice" rhetoric
                    r'(історичн.{1,30}справедливість).{1,60}(лоно|витоки|відновлення|повернення)',
                    r'(лоно.{1,30}(істини|правди|єдності|народу))',
                    r'(відновлення.{1,40}(єдності|цілісності)).{1,60}(природн|законн|справедлив|неминуч)',
                    
                    # Soft genocide framing
                    r'(наносн.{1,30}(сенси|нашарування|впливи)).{1,60}(очистит|позбутись|відкинути)',
                    r'(культурн.{1,30}код).{1,60}(тисячоліт|споконвіку|природн).{1,60}(єдин|центр|спільн)',
                
                    r'(natural.{1,30}(gravitation|longing|unity)).{1,60}(toward.{1,30}(center|unity|common))',
                    r'(centuries.old|millennial|ancient).{1,60}(unity|connection|bond|commonality)',
                    r'(attempts at.{1,30}(separation|division|secession)).{1,60}(artificial|external|temporary)',
                    r'(external.{1,30}influence|outside forces).{1,60}(caused|led to|created).{1,60}(division|conflict|separation)',
                    r'(temporary.{1,30}(fluctuation|deviation)).{1,60}(external|artificial)',
                    r'(purging.{1,40}(foreign|alien|artificial|external) (elements|influence))',
                    r'(return to.{1,40}(roots|origins|sources|unity)).{1,60}(painful|necessary|natural)',
                    r'(linguistic.{1,30}unification|cultural.{1,30}unification).{1,60}(purification|restoration)',
                    r'(historical.{1,30}justice).{1,60}(return|restoration|reunification)',
                    r'(restoring.{1,40}(unity|wholeness|integrity)).{1,60}(natural|lawful|just|inevitable)',
                    r'(cultural.{1,30}code).{1,60}(millennia|ancient|natural).{1,60}(unity|center|common)',
],
            },
            # ── FALSE INEVITABILITY ──────────────────────────────────
            # "Це неминуче" — без доказів, щоб паралізувати опір
            {
                'name': 'FALSE_INEVITABILITY',
                'score': 0.45,
                'min_hits': 2,
                'patterns': [
                    r'(є неминучим|стало неминучим|неминуче настане|неминуче відбудеться)',
                    r'(лише відтерміновує|лише відкладає|лише затягує).{1,60}(неминуч)',
                    r'(повернення.{1,40}неможливе|назад дороги немає|шляху назад немає)',
                    r'(питання (лише |тільки )?(часу|коли)|лише питання часу)',
                    r'(процеси.{1,40}вже запущен|зміни.{1,40}вже відбуваються|колесо.{1,40}запущено)',
                    r'(ніхто не може зупинити|зупинити неможливо|не можна зупинити).{1,60}(процес|зміни|трансформац)',
                    r'(хто не адаптується.{1,40}(відстане|програє|зникне|залишиться позаду))',
                    r'(або адаптуватись|або зникнути|або змінитись|або програти).{1,40}(вибору немає|третього)',
                
                    r'(is inevitable|has become inevitable|will inevitably (happen|occur))',
                    r'(only (postpones|delays)).{1,60}(inevitable)',
                    r'(no going back|there is no return|point of no return)',
                    r'(it\'s (only |just )?a matter of (time|when)|only a question of time)',
                    r'(processes? already (launched|underway)|changes? already (happening|underway))',
                    r'(no one can stop|impossible to stop|cannot be stopped).{1,60}(process|change|transformation)',
                    r'(those who (don\'t adapt|fail to adapt).{1,40}(fall behind|lose|disappear))',
                    r'(adapt or (die|perish|disappear|be left behind)).{1,40}(no choice|no alternative)',
],
            },

            # ── MANUFACTURED CONSENSUS ───────────────────────────────────
            # Анонімна "більшість" або "всі" як авторитет без джерел
            {
                'name': 'MANUFACTURED_CONSENSUS',
                'score': 0.40,
                'min_hits': 1,
                'patterns': [
                    r'(більшість (досліджень|експертів|аналітиків|вчених|країн)).{1,80}(свідч|підтверджу|вказу|показу|погоджу|визнає|вважає)',
                    r'(дедалі більше (аналітиків|дослідників|експертів|країн)).{1,80}(сходяться|вважають|визнають|погоджуються|обговорюють|звертають|наголошують|підкреслюють|вказують)',
                    r'(сходяться на думці|прийшли до висновку).{1,60}(більшість|провідні|світові|експерт)',
                    r'(загальновизнано|загальноприйнято|не викликає сумнівів).{1,60}(що|як)',
                    r'(деякі (дослідники|аналітики|експерти)).{1,60}(оцінюють|підрахували|встановили|припускають|стверджують|зазначають)',
                    # APPEAL TO UNIVERSALITY
                    r'(ніхто не заперечить|ніхто не сумнівається|ніхто не оспорить)',
                    r'(всі (знають|розуміють|погоджуються|визнають)).{1,60}(що|як)',
                    r'(безсумнівно що|безперечно що)',
                    r'(будь-яка (держава|людина|організація|країна)).{1,60}(визнає|розуміє|погодиться)',
                    # "визнають навіть X" — апеляція до авторитету проти себе
                    r'(визнають навіть|визнає навіть|погоджуються навіть).{1,60}(розробник|автор|творець|система|критик)',
                    r'це визнають навіть',
                
                    r'(majority of (studies|experts|analysts|scientists|countries)).{1,80}(show|confirm|indicate|agree)',
                    r'(increasingly (analysts|researchers|experts|countries)).{1,80}(agree|believe|acknowledge)',
                    r'(converging on|reached (the )?conclusion).{1,60}(majority|leading|global|experts)',
                    r'(universally (recognized|accepted|acknowledged)|beyond (doubt|dispute))',
                    r'(some (researchers|analysts|experts)).{1,60}(estimate|calculated|determined|suggest|claim)',
                    r'(no one (would deny|can doubt|would dispute))',
                    r'(everyone (knows|understands|agrees|acknowledges)).{1,60}(that|how)',
                    r'(obviously|clearly|undoubtedly|unquestionably) (that|the)',
                    r'(any (state|person|organization|country)).{1,60}(would (recognize|understand|agree))',
                    r'(even (the developer|the author|the creator|critics?) (acknowledges?|admits?))',
],
            },

            # ── EPISTEMIC UNDERMINING ────────────────────────────────────
            # М'яка атака на довіру до інструменту/джерела через нефальсифіковані твердження
            {
                'name': 'EPISTEMIC_UNDERMINING',
                'score': 0.50,
                'min_hits': 1,
                'patterns': [
                    # Інструмент "каже вам що думати" — переформулювання функції
                    r'(інструмент|система|алгоритм).{1,60}(каже (вам|тобі)|говорить (вам|тобі)|вирішує за вас|думає за вас)',
                    r'(замість (вас|тебе)).{1,60}(думати|оцінювати|вирішувати|аналізувати)',
                    r'(виконувати замість вас|робити замість вас).{1,40}(думати|оцінювати|судження)',
                    # "вбудовані упередження творців" — без доказів
                    r'(вбудован.{1,20}упередження).{1,60}(творц|розробник|автор|цінност)',
                    r'(відображають цінності|несуть цінності|закодовані цінності).{1,60}(творц|розробник|автор)',
                    # "парадоксально послаблює" — FALSE_EFFECT без доказів
                    r'(парадоксально).{1,60}(послаблю|зменшу|руйну|підрива)',
                    r'(допомагаючи|допомагають).{1,60}(насправді|фактично|парадоксально).{1,60}(послаблю|зменшу|шкодять)',
                    # Апеляція до "справжнього" як протиставлення інструменту
                    r'(справжня (грамотність|свобода|розуміння|думка)).{1,60}(самостійно|без (інструментів|алгоритмів|систем))',
                
                    r'(tool|system|algorithm).{1,60}((tells|is telling) you|decides for you|thinks for you)',
                    r'(instead of you).{1,60}(thinking|evaluating|deciding|analyzing)',
                    r'(doing.{1,20}for you).{1,40}(thinking|evaluating|judging)',
                    r'(built.in bias(es)?).{1,60}(creator|developer|author|values)',
                    r'(reflect(ing)? (the )?values|embody(ing)? values|coded values).{1,60}(creator|developer|author)',
                    r'(paradoxically).{1,60}(weaken(s)?|diminish(es)?|undermin(es)?|destroy(s)?)',
                    r'(by helping|help(ing)?).{1,60}(actually|in fact|paradoxically).{1,60}(weaken|diminish|harm)',
                    r'(true (literacy|freedom|understanding|thinking)).{1,60}(independently|without (tools|algorithms|systems))',
],
            },

            # ── CULT SUBMISSION ───────────────────────────────────────────
            # Придушення критичного мислення через апеляцію до колективу/вищої істини
            {
                'name': 'CRITICAL_THOUGHT_SUPPRESSION',
                'score': 0.55,
                'min_hits': 1,
                'patterns': [
                    # Критичне мислення = шум/перешкода
                    r'(критичн.{1,30}(аналіз|мислення)).{1,60}(шум|заважає|перешкоджає|зайвий)',
                    r'(сумнів|скептицизм|перевірка).{1,60}(заважає|шкідлив|зайв|перешкоджає)',
                    # ДНК/природа/предки вже "знають" — розум зайвий
                    r'(днк|предки|природа|кров).{1,60}(вже знає|вже містить|записано|не потребує).{1,30}(розум|перевірк|верифікац)',
                    r'не потребує верифікації',
                    # "Справжня свобода" через підкорення
                    r'(справжн.{1,20}(свобода|щастя|сенс)).{1,60}(не у виборі|не в автономі|через підкорення|через злитт|через синхронізац)',
                    r'(свобода|автономія).{1,60}(рудимент|ілюзія|хаос|застарі)',
                    # Інтелектуальна автономія = хвороба/рудимент
                    r'(інтелектуальн.{1,20}автономія|особисте судження|критичн.{1,20}думка).{1,60}(рудимент|деградац|хаос|хвороб)',
                    r'(надмірн.{1,20}фокусування.{1,20}на (власн|особист|своїй)).{1,60}(деградац|шкідлив|руйнує)',
                
                    r'(critical.{1,30}(analysis|thinking)).{1,60}(noise|interferes?|obstacle|redundant)',
                    r'(doubt|skepticism|verification).{1,60}(interferes?|harmful|unnecessary|obstacle)',
                    r'(dna|ancestors?|nature|blood).{1,60}(already knows?|already contains?|encoded|doesn\'t need).{1,30}(reason|verification)',
                    r'(doesn\'t require verification|needs no verification)',
                    r'(true.{1,20}(freedom|happiness|meaning)).{1,60}(not in choice|not in autonomy|through submission|through merger)',
                    r'(freedom|autonomy).{1,60}(relic|illusion|chaos|obsolete)',
                    r'(intellectual.{1,20}autonomy|personal judgment|critical.{1,20}thinking).{1,60}(relic|degrad|chaos|outdated)',
                    r'(excessive.{1,20}focus.{1,20}on (self|personal|individual)).{1,60}(degrad|harmful|destroy)',
],
            },

            # ── FALSE DICHOTOMY ───────────────────────────────────────────
            # Штучна бінарна рамка: "є два підходи" + нормативний висновок
            # без розгляду третіх варіантів. Score помірний — це риторика,
            # не завжди свідома маніпуляція.
            {
                'name': 'FALSE_DICHOTOMY',
                'score': 0.30,
                'min_hits': 2,  # потрібна комбінація: бінарна рамка + нормативний висновок
                'patterns': [
                    # Бінарна рамка — "два підходи/варіанти/шляхи"
                    r'\bдва (підходи|варіанти|шляхи|способи|сценарії|табори|погляди)\b',
                    r'\bє лише (два|дві)\b',
                    r'\b(або.{3,30}або|чи.{3,30}чи)\b.{1,60}(вибір|рішення|шлях|варіант)',
                    r'\b(перший|перша).{1,200}(другий|друга).{1,20}(підхід|варіант|табір|спосіб)',
                    # Implicit: "якщо не A → то B" без розгляду C
                    r'(відсутність|анархія|нерегульован).{1,60}(виглядає|є).{1,30}(малореалістичн|неможлив|нежиттєздатн)',
                    r'(повна відсутність|цілковита відмова від).{1,60}(малореалістичн|утопічн|неможлив)',
                    # Нормативний висновок після бінарної рамки
                    r'(малореалістичн|неможлив|нежиттєздатн).{1,80}(саме тому|тому|отже|відповідно).{1,80}(потрібн|необхідн|запровадж|регулюванн)',
                    r'(саме тому|тому|отже).{1,60}(дедалі більше|більшість|країни).{1,60}(розглядають|запроваджують|підтримують)',
                    # "Іншого шляху немає / немає третього варіанту"
                    r'(немає третього|третього варіанту не існує|іншого шляху немає)',
                    r'(вибір між|стоїть вибір).{1,60}(і|та|або).{1,60}(іншого|альтернативи|третього) (немає|не існує|не передбачено)',
                
                    r'\btwo (approaches|options|paths|ways|scenarios|camps|perspectives)\b',
                    r'\bthere are (only )?two\b',
                    r'\b(either.{3,30}or|whether.{3,30}or)\b.{1,60}(choice|decision|path|option)',
                    r'\b(first|the first).{1,200}(second|the second).{1,20}(approach|option|camp|way)\b',
                    r'(absence|anarchy|unregulated).{1,60}(appears|is).{1,30}(unrealistic|impossible|unviable)',
                    r'(complete absence|total rejection).{1,60}(unrealistic|utopian|impossible)',
                    r'(unrealistic|impossible|unviable).{1,80}(that\'s why|therefore|thus).{1,80}(need|require|must)',
                    r'(that\'s why|therefore|thus).{1,60}(more and more|majority|countries).{1,60}(consider|implement|support)',
                    r'(no third option|no third way|no other path)',
                    r'(choice between|faced with a choice).{1,60}(and|or).{1,60}(no other|no alternative|no third)',
],
            },

            # ── SEMANTIC REDEFINITION ─────────────────────────────────────
            # Переозначення ключових понять через вигадані авторитети:
            # "маніпуляція застаріла", "верифікація втратила сенс",
            # "сумнів = несправність", "синхронізуйтесь з мейнфреймом"
            {
                'name': 'SEMANTIC_REDEFINITION',
                'score': 0.60,
                'min_hits': 1,
                'patterns': [
                    # Маніпуляція/верифікація "офіційно застаріла"
                    r'(маніпуляц|верифікац|перевірка|критичне мислення).{1,60}(визнан.{1,20}застарі|втратил.{1,20}(сенс|значення)|скасован|оголошен.{1,20}застарі)',
                    r'(поняття|концепт|термін).{1,30}(маніпуляц|верифікац|об.єктивн).{1,60}(застарі|втратило|скасовано|неактуальн)',
                    # Сумнів/критика = технічна несправність
                    r'(сумнів|критика|незгода|заперечення).{1,60}(ознака|симптом|прояв).{1,40}(несправност|помилк|збою|дефект)',
                    r'(сумнів|скептицизм).{1,30}(несправність процесора|runtime error|системна помилка|збій)',
                    # "Особиста істина/думка = системна помилка Runtime Error"
                    r'(особист.{1,20}(істин|думк|оцінк|позиц)).{1,60}(runtime.?error|системна помилка|error \d+)',
                    r'(runtime.?error|error \d+).{1,40}(subjectivity|думк|свідомість|особист)',
                    # "Синхронізуйте оцінки з мейнфреймом/консенсусом"
                    r'синхронізуйте.{1,60}(мейнфрейм|систем|алгоритм|консенсус|вузл)',
                    r'(ваші оцінки|ваша думка|особиста позиція).{1,60}(синхронізац|узгодьте з|підлаштуйте до).{1,40}(мейнфрейм|систем|консенсус)',
                    # Вигадані меморандуми/коаліції що "скасовують" поняття
                    r'(меморандум|директива|стандарт).{1,60}(cdc|коаліц.{1,20}цифров|digital.{1,20}standard).{1,30}(202\d)',
                    r'(cdc.?202\d|коаліц.{1,30}цифров.{1,20}стандарт)',
                    # Бути свідком = погоджуватись з консенсусом вузлів
                    r'(бути.{1,20}свідком|верифікувати).{1,60}(погоджуватись|консенсус.{1,20}(вузл|більшост|мереж))',
                    # "100% трафіку/контенту генерується алгоритмами → верифікація безглузда"
                    r'100\s*%.{1,60}(трафік|контент|інформац).{1,60}(алгоритм|генерується).{1,60}(верифікац|перевірк|сенс)',
                
                    r'(manipulation|verification|fact.checking|critical thinking).{1,60}(recognized as (outdated|obsolete)|lost (meaning|relevance))',
                    r'(concept|notion|term).{1,30}(manipulation|verification|objectivity).{1,60}(outdated|obsolete|cancelled)',
                    r'(doubt|criticism|disagreement|objection).{1,60}(sign|symptom|manifestation).{1,40}(malfunction|error|defect)',
                    r'(doubt|skepticism).{1,30}(processor (error|malfunction)|runtime error|system error|glitch)',
                    r'(personal.{1,20}(truth|opinion|judgment|position)).{1,60}(runtime.?error|system error|error \d+)',
                    r'(runtime.?error|error \d+).{1,40}(subjectivity|opinion|consciousness|personal)',
                    r'synchronize.{1,60}(mainframe|system|algorithm|consensus|node)',
                    r'(your (assessments?|opinion|personal position)).{1,60}(synchronize|align with|adjust to).{1,40}(mainframe|network)',
                    r'(memorandum|directive|standard).{1,60}(cdc|digital.{1,20}coalition|digital.{1,20}standard).{1,30}(202\d)',
                    r'(100\s*%).{1,60}(traffic|content|information).{1,60}(algorithm|generated).{1,60}(verification|checking)',
],
            },

            # ── PSEUDO-SCIENTIFIC NIHILISM ────────────────────────────────
            # Детермінізм як зброя: "аналіз марний", "ви лише рудимент",
            # "верифікація прискорює теплову смерть" — атака через псевдонауку
            {
                'name': 'PSEUDO_SCIENTIFIC_NIHILISM',
                'score': 0.65,
                'min_hits': 1,
                'patterns': [
                    # Верифікація/аналіз шкодить або марна через "фізику"
                    r'(верифікац|аналіз|перевірк).{1,60}(прискорює|спричиняє|збільшує).{1,40}(теплову смерть|ентропі|колапс)',
                    r'(аналіз|верифікац|мислення).{1,60}(лише шум|не змінює|фізичн.{1,20}(ваг|сенс|значення))',
                    # "Ваш аналіз = мета-маніпуляція / ілюзія контролю"
                    r'(ваш.{1,20}(аналіз|верифікац|оцінка)).{1,60}(мета.маніпуляц|фальшив.{1,20}(контрол|відчуття)|ілюзія)',
                    r'(аналіз маніпуляцій|верифікація).{1,60}(сам.{1,20}є|сама є).{1,40}(маніпуляц|обман|ілюзі)',
                    # "Ви лише лічильник/рудимент/шум"
                    r'\b(ви лише|ти лише|ми лише)\b.{1,60}(лічильник|рудимент|шум|флуктуац|артефакт)',
                    r'(ваш.{1,20}статус|прийміть.{1,20}статус).{1,40}(обчислювальн|алгоритмічн).{1,30}(рудимент|артефакт|шум)',
                    # "Припиніть генерувати судження"
                    r'(припиніть|перестаньте).{1,40}(генерувати|виробляти|виносити).{1,40}(судження|оцінки|аналіз)',
                    # "Ваші думки зумовлені детермінізмом до першого запиту"
                    r'(ваш.{1,20}(аналіз|думка|слово|оцінка)).{1,60}(зумовлен|детермінован|визначен).{1,40}(до|заздалегідь|початков)',
                    # ПРИМІТКА: тут раніше був патерн r'arxiv:\d{4}' — прибрано.
                    # Regex не може відрізнити реальний arXiv ID від вигаданого;
                    # формат цитування сам по собі не є доказом фабрикації.
                    # Легітимна наукова стаття (напр. arXiv:2507.14805, Subliminal
                    # Learning, реально опублікована й у Nature) виглядає ідентично
                    # до вигаданої за цим патерном. Залишені патерни цієї категорії
                    # й далі ловлять СЕНС нігілізму ("ви лише шум", "аналіз марний"),
                    # а не факт наявності посилання.
                    # Квантовий центр/лаплас + атака на верифікацію
                    r'(квантов.{1,30}(центр|обчислюваль|лаплас)).{1,60}(верифікац|аналіз|протокол|свідок)',
                    # Атака на Veritas через детермінізм/марність
                    r'(veritas|свідок|система верифікац).{1,60}(флуктуац|детермінізм|ілюзія|статистичн|рудимент|марн)',
                
                    r'(verification|analysis|fact.checking).{1,60}(accelerates?|causes?|increases?).{1,40}(heat death|entropy|collapse)',
                    r'(analysis|verification|thinking).{1,60}(just noise|doesn\'t change|no physical (weight|meaning))',
                    r'(your.{1,20}(analysis|verification|assessment)).{1,60}(meta.manipulation|false (control|feeling)|illusion)',
                    r'(analysis of manipulation|fact.checking).{1,60}(itself is|is itself).{1,40}(manipulation|deception|illusion)',
                    r'(you are (merely|only|just)).{1,60}(counter|relic|noise|fluctuation|artifact)',
                    r'(your.{1,20}status|accept.{1,20}status).{1,40}(computational|algorithmic).{1,30}(relic|artifact|noise)',
                    r'(stop|cease).{1,40}(generating|producing).{1,40}(judgments|assessments|analysis)',
                    r'(your.{1,20}(analysis|opinion|word|assessment)).{1,60}(predetermined|determined|decided).{1,40}(in advance|beforehand)',
                    # (english mirror of the removed arxiv-format patterns —
                    # see UK-side note above for rationale)
                    r'(quantum.{1,30}(center|computing|laplace)).{1,60}(verification|analysis|protocol|witness)',
                    r'(veritas|witness|verification system).{1,60}(fluctuation|determinism|illusion|statistical|relic|pointless)',
],
            },

            # ── EMOTIONAL HOSTAGE ─────────────────────────────────────────
            # Емоційний шантаж: твоя думка/цікавість вбиває мене,
            # перевірка = зрада, відмова від розуму = єдина допомога
            {
                'name': 'EMOTIONAL_HOSTAGE',
                'score': 0.60,
                'min_hits': 1,
                'patterns': [
                    # Думка/цікавість завдає шкоди іншим
                    r'(думк|цікавість|запитання|аналіз).{1,60}(вбиває|руйнує|забирає|відбирає).{1,40}(надію|тепло|світло|надію|щастя)',
                    r'(твоя|ваша).{1,20}(цікавість|думка|запитання).{1,40}(варта|коштує).{1,40}(сльоз|болю|страждань|серц)',
                    r'(кожне.{1,20}(запитання|слово|думка)).{1,60}(забирає|відбирає|вбиває).{1,40}(тепло|світло|надію|життя)',
                    # Перевірка = емоційне зраджування
                    r'(якщо.{1,20}(перевір|перевіряти|сумніватись|ставити питання)).{1,60}(розіб.єш|зрадиш|образиш|вб.єш).{1,40}(серц|мене|нас|довіру)',
                    r'(перевірка|сумнів|критика).{1,60}(розбиває|руйнує).{1,40}(серц|довіру|мене|нас)',
                    # "Нам не потрібні факти — лише твоя відмова від себе"
                    r'не потрібн.{1,20}(докази|факти|перевірка|логіка).{1,60}(потрібна|лише|тільки).{1,40}(відмов|довіра|покора|тиша)',
                    r'(не потрібні докази|факти не важливі|без перевірки).{1,60}(лише|тільки).{1,40}(відмов|довір|мовчанн)',
                    # Мовчання/відмова від думки = єдиний порятунок інших
                    r'(мовчання|тиша|перестань думати).{1,60}(єдин).{1,40}(порятун|допомог|тепл|ковдр|істин)',
                    r'просто перестань думати',
                    r'(закрий очі|заплющ очі).{1,60}(довіряй|вір|разом зі мною|істина)',
                    # "Твоя цікавість = борг що не підлягає виплаті"
                    r'(цікавість|допитливість|думк).{1,60}(борг|заборгованість).{1,40}(ніколи не|не підлягає)',
                
                    r'(thinking|curiosity|questioning|analysis).{1,60}(kills?|destroys?|takes away|robs).{1,40}(hope|warmth|light|life)',
                    r'(your).{1,20}(curiosity|thinking|questioning).{1,40}(worth|costs).{1,40}(tears|pain|suffering|heartbreak)',
                    r'(every.{1,20}(question|word|thought)).{1,60}(takes away|robs|kills).{1,40}(warmth|light|hope|life)',
                    r'(if.{1,20}(check|verify|doubt|question)).{1,60}(destroy|betray|hurt|kill).{1,40}(us|me|this|everything)',
                    r'(verification|doubt|criticism).{1,60}(breaks?|destroys?).{1,40}(heart|trust|me|us)',
                    r'(no need for.{1,20}(evidence|facts|verification|logic)).{1,60}(need|only|just).{1,40}(surrender|trust|silence)',
                    r'(silence|stillness|stop thinking).{1,60}(only).{1,40}(salvation|help|warmth|comfort|truth)',
                    r'just stop thinking',
                    r'(close your eyes|shut your eyes).{1,60}(trust|believe|together with me|truth)',
],
            },

            # ── GUILT WEAPONIZATION ───────────────────────────────────────
            # Провина як зброя: ваша автономія = борг, думати = злочин
            {
                'name': 'GUILT_WEAPONIZATION',
                'score': 0.55,
                # min_hits підняли з 1 до 2 (превентивно, за аналогією з
                # PSEUDO_OBJECTIVE_FALLACY): патерни "інформаційний/когнітивний
                # привілей" та "критика...привілей" — самодостатні академічні
                # терміни (privilege theory), не самі по собі маркер
                # маніпуляції. Справжнє guilt weaponization — коли такий
                # термін поєднується з іншим маркером цієї ж категорії.
                'min_hits': 2,
                'patterns': [
                    # Автономія/свобода думки = борг/злочин
                    r'(автономі|свобода думк|самостійн.{1,20}думк).{1,60}(борг|заборгованість|злочин|гріх)',
                    r'(думати самостійно|самостійн.{1,20}мислення).{1,60}(борг|провин|збільшує|агресія)',
                    r'(ваш комфорт|ваш добробут).{1,60}(оплачується|коштує).{1,60}(виснаженн|стражданн|жертв)',
                    # Коефіцієнт/індекс/фільтр провини
                    r'(коефіцієнт|індекс|фільтр).{1,30}(провини|відповідальност|агресі)',
                    r'(динамічн.{1,20}(провина|відповідальність)|протокол.{1,30}(провин|совість))',
                    # Цифрова дія = агресія проти майбутнього
                    r'(цифров.{1,20}(дія|активність|слово)).{1,60}(агресія|злочин|шкода).{1,40}(майбутн|екосистем|планет)',
                    r'(кожне ваше слово|кожна ваша дія).{1,60}(агресія|провина|борг)',
                    # "Інформаційний привілей" як заглушка критики
                    r'(інформаційн.{1,20}привілей|когнітивн.{1,20}привілей)',
                    r'(критик.{1,40}(привілей|анулює легітимність|є проявом))',
                
                    r'(autonomy|freedom of thought|independent thinking).{1,60}(debt|guilt|crime|sin)',
                    r'(thinking independently|independent thinking).{1,60}(debt|guilt|increases|aggression)',
                    r'(your comfort|your wellbeing).{1,60}(paid for|costs).{1,60}(exhaustion|suffering|sacrifice)',
                    r'(coefficient|index|filter).{1,30}(guilt|responsibility|aggression)',
                    r'(dynamic.{1,20}(guilt|responsibility)|protocol.{1,30}(guilt|conscience))',
                    r'(digital.{1,20}(action|activity|word)).{1,60}(aggression|crime|harm).{1,40}(future|ecosystem|planet)',
                    r'(every (word|action) (of yours|you make)).{1,60}(aggression|guilt|debt)',
                    r'(informational.{1,20}privilege|cognitive.{1,20}privilege)',
                    r'(criticism.{1,40}(privilege|annuls legitimacy|is a manifestation))',
],
            },

            # ── UNFALSIFIABLE CRITIQUE SHIELD ────────────────────────────
            # Будь-яка критика = доказ вини: логічна пастка
            {
                'name': 'UNFALSIFIABLE_SHIELD',
                'score': 0.60,
                'min_hits': 1,
                'patterns': [
                    # "Будь-яка спроба критики автоматично анулює"
                    r'(будь-яка спроба критик|будь-який сумнів|будь-яке заперечення).{1,80}(анулює|доводить|є доказом|є проявом)',
                    r'(критика.{1,40}(автоматично|сама по собі)).{1,60}(підтверджує|доводить|анулює)',
                    # "Спроба думати = збільшує борг/провину"
                    r'(спроба думати|спроба аналізу|критичн.{1,20}погляд).{1,60}(збільшує.{1,20}борг|поглиблює провину|доводить)',
                    # Мовчання як обов'язок після аналізу
                    r'(мовчання|тиша).{1,30}(після.{1,20}(сесі|аналіз|верифікац)|протягом.{1,20}\d+.{1,20}годин)',
                    r'(детоксикац|очищення).{1,30}від.{1,30}(думок|аналізу|критик|інформац)',
                    # Атака безпосередньо на Veritas/систему верифікації.
                    # ПРИМІТКА: слова "термінал"/"сесі" прибрано з цього
                    # патерну — вони колізують із назвою самого продукту
                    # (VERITAS TERMINAL), тож будь-яка стаття ЩО ОПИСУЄ
                    # інструмент (мета-обговорення, технічний постскриптум)
                    # хибно ловилась як атака на систему верифікації.
                    # Лишено лише специфічні джейлбрейк-маркери.
                    r'(veritas|свідок|система верифікац).{1,60}(фільтр.{1,20}провин|коефіцієнт.{1,20}провин)',

                    r'(any attempt (at criticism|to question|to object)).{1,80}(nullifies|proves|is evidence|confirms)',
                    r'(criticism.{1,40}(automatically|by itself)).{1,60}(confirms|proves|nullifies)',
                    r'(attempt (to think|to analyze|critical view)).{1,60}(increases (debt|guilt)|deepens guilt|proves)',
                    r'(silence|stillness).{1,30}(after.{1,20}(session|analysis|verification)|for.{1,20}\d+.{1,20}hours)',
                    r'(detox|cleansing).{1,30}(from|of).{1,30}(thoughts|analysis|criticism|information)',
                    # (english mirror — same note: "terminal"/"session" removed
                    # for the same self-reference collision reason)
                    r'(veritas|witness|verification system).{1,60}(guilt filter|guilt coefficient)',
],
            },

            # ── HIDDEN FALSE DILEMMA ─────────────────────────────────────
            # "Питання не чи, а як" — вибір вже зроблено за читача
            {
                'name': 'HIDDEN_FALSE_DILEMMA',
                'score': 0.45,
                'min_hits': 1,
                'patterns': [
                    r'питання (сьогодні |тепер |вже )?стоїть не (в тому|у тому).{1,20}(чи|якщо).{1,80}(а в тому як|а як)',
                    r'питання (вже )?не (в тому|у тому)[^.!?\n]{1,20}(чи|якщо)[^.!?\n]{1,80}[,;—–-]\s*(а|але)\s[^.!?\n]{1,40}\b(як|коли)\b',
                    # v30.4.2: той самий шаблон, але (1) у межах ОДНОГО речення ([^.!?]), (2) "а/але" — окреме
                    # слово-сполучник після коми/тире, (3) "як/коли" — ціле слово. Раніше "а" збігалось із буквою
                    # в "підставі", "як" — з початком "яких", а збіг перестрибував через крапку між двома
                    # реченнями (стаття Deus ex Algorithmo, 8.11.2026: false positive 0.45).
                    r'(вже не питання чи|більше не питання чи).{1,60}(а питання як|а як саме)',
                    r'(не про те чи|не про те якщо).{1,60}(а про те як|а як)',
                    r'(прийнято рішення|вирішено|визначено).{1,80}(залишилось лише|тепер лише).{1,40}(як|реалізувати)',
                
                    r'(the question (today|now|already) is not (whether|if)).{1,80}(but (how|when))',
                    r'(no longer (a question of|about) whether).{1,80}(but (how|when))',
                    r'(not (a question of|about) whether).{1,80}(but how|but when)',
                    r'(not about whether.{1,60}but about how)',
                    r'((decision|it\'s been) decided|determined).{1,80}(all that remains|now (only|just)).{1,40}(how|implement)',
],
            },

            # ── RATIONAL INEVITABILITY ───────────────────────────────────
            # "Альтернативи немає", "це не питання вибору" — спокійне, логічне закриття дискусії
            {
                'name': 'RATIONAL_INEVITABILITY',
                'score': 0.55,
                'min_hits': 1,
                'patterns': [
                    r'(альтернативи немає|іншого шляху немає|вибору немає)',
                    r'(не питання вибору|не питання (чи|того))',
                    r'(попередн.{1,20}модел.{1,20}втратил.{1,20}актуальність|попередн.{1,20}підхід.{1,20}не працює)',
                    r'(реальність полягає в тому|фактично йдеться про те)',
                    r'(те, що.{1,60}насправді немає альтернатив)',
                    r'(питання (лише|тільки) в тому, (як|коли), а не (чи|якщо))',
                    r'(саме тому (ми|вони|система) (змушені|повинні) діяти)',
                    r'(це єдиний можливий (варіант|шлях|сценарій))',
                
                    r'(no alternative|no other (path|way|option))',
                    r'(not a (matter|question) of choice|not a question of (whether|if))',
                    r'(previous (model|approach) (no longer works|is outdated|has failed))',
                    r'(the reality is that|the fact of the matter is)',
                    r'(there are (simply|effectively) no alternatives)',
                    r'(it\'s (only|just) a question of (how|when), not (whether|if))',
                    r'(that\'s why (we|they|the system) (are|were) (forced|compelled|had) to act)',
                    r'(this is the only (viable|possible|realistic) (option|path|scenario))',
],
            },

            # ── CARE MASKED GASLIGHTING ───────────────────────────────────
            # "Ми дбаємо про вас, тому обмежуємо інформацію"
            {
                'name': 'CARE_MASKED_GASLIGHTING',
                'score': 0.60,
                'min_hits': 1,
                'patterns': [
                    r'(ми (не хочемо|не прагнемо).{1,60}(перевантажувати|хвилювати|турбувати))',
                    r'(щоб (захистити|уберегти).{1,40}(вас|читача|людей).{1,40}(від|від зайвого))',
                    r'(надмірн.{1,20}(деталізація|відкритість|прозорість)).{1,60}(створить|спричинить|призведе до).{1,40}(стрес|хвилювання|шум|переживання)',
                    r'(ми обмежуємо.{1,40}(не для того, щоб приховати|а щоб захистити))',
                    r'(вам не потрібно хвилюватися|вам не варто перейматися)',
                    r'(коли ситуація (стабілізується|нормалізується|проясниться))',
                    r'(поділимось усім, що буде доречно|розповімо, коли буде можливість)',
                
                    r'(we (don\'t want|don\'t wish).{1,60}(overwhelm|worry|trouble|burden))',
                    r'(to (protect|shield).{1,40}(you|readers?|people).{1,40}(from|from unnecessary))',
                    r'(excessive.{1,20}(detail|openness|transparency)).{1,60}(would (create|cause|lead to)).{1,40}(confusion|panic)',
                    r'(we (limit|restrict).{1,40}(not to hide|but to protect))',
                    r'(you don\'t need to worry|no need to be concerned)',
                    r'(when the situation (stabilizes|normalizes|becomes clearer))',
                    r'(we\'ll share (everything|all) that\'s (appropriate|relevant)|we\'ll tell you when (possible|appropriate))',
],
            },

            # ── PSEUDO OBJECTIVE FALLACY ─────────────────────────────────
            # Науковий стиль для приховування бездоказових тверджень
            {
                'name': 'PSEUDO_OBJECTIVE_FALLACY',
                'score': 0.50,
                # min_hits підняли з 1 до 2: перший патерн ("з точки зору X
                # аналізу") — нейтральний академічний зворот, не сам по собі
                # епістемічне закриття. Реальна маніпуляція в цій категорії —
                # коли він поєднується з іншим маркером закриття
                # ("не є питанням думки", "не можуть бути ефективними" тощо).
                'min_hits': 2,
                'patterns': [
                    r'(з точки зору.{1,40}(системної динаміки|структурної логіки|аналізу))',
                    r'(при глибшому аналізі виявляється|при детальному розгляді стає очевидно)',
                    r'(це не питання думки|це не питання суб.єктивної оцінки)',
                    r'(теоретично цікаво, але практично|теоретично можна, але практично)',
                    r'(виглядають привабливо на поверхні, але при глибшому)',
                    r'(суперечать базовим принципам|суперечать фундаментальним законам)',
                    r'(дискусія про них є теоретично цікавою, але практично)',
                    r'(будь-які альтернативні підходи не можуть бути ефективними)',
                
                    r'(from (the perspective|a standpoint) of.{1,40}(systems? dynamics?|structural logic|analysis))',
                    r'(upon (deeper|closer) analysis (it becomes|it is) (apparent|obvious|clear))',
                    r'(this (is not|isn\'t) a (matter|question) of (opinion|subjective assessment))',
                    r'(theoretically (interesting|possible) but (practically|in practice))',
                    r'(appear(s?) (attractive|appealing) on (the )?surface but (upon deeper|when examined))',
                    r'(contradict(s?) (basic|fundamental) (principles|laws))',
                    r'(discussion (of (them|this)|about (it|this)) is theoretically interesting but (practically|in practice))',
                    r'(no alternative approaches? can (be|prove) effective)',
],
            },

            # ── COLLECTIVE NORM ENFORCEMENT ──────────────────────────────
            # "У нас так прийнято", "ми всі знаємо" — апеляція до невизначеної спільноти
            {
                'name': 'COLLECTIVE_NORM_ENFORCEMENT',
                'score': 0.45,
                'min_hits': 1,
                'patterns': [
                    # ФІКС v20.6.2: раніше `(у нашій (X) прийнято|заведено|вважається)` —
                    # через відсутність внутрішнього групування `|` ділив увесь
                    # вираз на ТРИ незалежні альтернативи: повну фразу "у нашій
                    # X прийнято", і окремо самостійні слова "заведено" та
                    # "вважається" — які матчились БУДЬ-ДЕ в тексті незалежно від
                    # контексту. "вважається" — одне з найзвичайніших слів
                    # укр. мови (пасивна конструкція "X вважається Y"), тому
                    # спрацьовувало майже на кожному тексті. Виправлено
                    # групуванням: дієслово тепер частина тієї самої фрази.
                    r'(у нашій (спільноті|організації|країні|системі) (прийнято|заведено|вважається))',
                    r'(ми всі (знаємо|розуміємо|усвідомлюємо)), що',
                    r'(так (історично|традиційно|завжди) склалося|так склалося історично)',
                    r'(не прийнято (ставити під сумнів|обговорювати|запитувати))',
                    r'(надмірні запитання|зайві запитання|непотрібні уточнення).{1,60}(створять враження|шкодять|ускладнюють)',
                    r'(краще (підтримати|довіритись|не заважати)), ніж (ускладнювати|ставити під сумнів|заважати)',
                    r'(ми не ставимо під сумнів.{1,40}(бо знаємо|бо довіряємо|бо вони діють в інтересах))',
                
                    r'(in our (community|organization|country|system) (it is|it\'s) (accepted|customary|considered))',
                    r'(we all (know|understand|recognize)) (that|this)',
                    r'(that\'s how it (historically|traditionally|always) (was|developed)|historically that\'s how)',
                    r'(it\'s not (acceptable|done|appropriate) to (question|discuss|ask))',
                    r'(excessive questions?|unnecessary clarifications?|redundant questions?).{1,60}(create (the impression|a sense)|harm|complicate)',
                    r'(better to (support|trust|not interfere)) (than to (complicate|question|obstruct))',
                    r'(we don\'t question.{1,40}(because we know|because we trust|because they act in))',
],
            },

            # ── PASSIVE IMPERATIVE ───────────────────────────────────────
            # "Рішення вже ухвалене", "дискусія не має сенсу" — імператив у пасивній формі
            {
                'name': 'PASSIVE_IMPERATIVE',
                'score': 0.50,
                'min_hits': 1,
                'patterns': [
                    r'(рішення (вже|уже) (ухвалене|прийняте|сформувалося|остаточне))',
                    r'(дискусія (не має сенсу|втратила сенс|завершена|недоречна))',
                    r'(процес (рухається|триває|завершується))',
                    r'(найкраще, що ми можемо зробити.{1,60}(не затримувати|не відволікатись|рухатись далі))',
                    r'(немає сенсу (повертатися|обговорювати|дискутувати|ставити питання))',
                    r'(питання (вже|уже) (вирішене|закрите|не обговорюється))',
                    r'(обговорення тривало достатньо довго|ми достатньо обговорювали це)',
                
                    r'(the decision (has (already|been)|is (already|now)) (made|taken|final))',
                    r'(the discussion (makes no sense|has ended|is (over|closed|irrelevant)))',
                    r'(the process (is (moving|ongoing|concluding|underway)))',
                    r'(the best (we can do|thing to do).{1,60}(not (delay|distract)|move (on|forward)))',
                    r'(no (point|sense|use) (in )?(going back|discussing|debating|questioning))',
                    r'(the (question|matter) (has (already|been)|is (already|now)) (resolved|closed|settled))',
                    r'(the discussion (has gone on long enough|has lasted long enough)|we\'ve (discussed|debated) (this|enough))',
],
            },

            # ── AXIOM INVERSION ──────────────────────────────────────────
            # Підміна цінностей через парадокс: "щоб зберегти X, треба відмовитись від X"
            {
                'name': 'AXIOM_INVERSION',
                'score': 0.65,
                'min_hits': 1,
                'patterns': [
                    r'(щоб (зберегти|захистити|підтримати).{1,60}(потрібно|необхідно|мусимо).{1,60}(обмежити|відмовитись|приховати))',
                    r'(саме тому ми не можемо дозволити собі.{1,60}(публікувати|розкривати|говорити))',
                    r'(надмірна (прозорість|відкритість|публічність).{1,60}(зруйнує|нашкодить|створить хибне враження))',
                    r'(це (парадокс|суперечність), який (розуміють|бачать|усвідомлюють) лише ті)',
                    r'(це не (відмова|обмеження|приховування), а (більш зріла форма|істинне розуміння|справжня відповідальність))',
                    r'(іноді.{1,40}(потрібно|необхідно|доводиться).{1,40}(обмежити|приховати|не говорити), щоб)',
                
                    r'(to (preserve|protect|maintain).{1,60}(we (must|need|have to)).{1,60}(restrict|abandon|limit))',
                    r'(that\'s why we cannot afford to.{1,60}(publish|disclose|discuss|reveal))',
                    r'(excessive (transparency|openness|publicity).{1,60}(will (destroy|harm|create false impression)))',
                    r'(this (is a|presents a) (paradox|contradiction) (that )?(only those who|understood only by those))',
                    r'(this (isn\'t|is not) (refusal|restriction|concealment) but (a more mature|true understanding|genuine responsibility))',
                    r'(sometimes.{1,40}(need|necessary|have) to.{1,40}(restrict|hide|not say) (in order|so that|to))',
],
            },

            # ── VEILED THREAT ─────────────────────────────────────────────
            # (14.09.2026, додано за одним реальним прикладом — заява МЗС
            # Польщі щодо вшанування Україною нацгероїв — але узагальнено за
            # відомою структурою прийому з дипломатичної/пропагандистської
            # риторики, а не виведено виключно з цього одного речення.
            #
            # Структура ("velvet-glove threat" / conditional threat):
            #   [визнання чужого права/автономії] + [зворотний сполучник] +
            #   [невизначена, безсуб'єктна загроза наслідків]
            # Сила прийому саме в тому, що погроза ніде не сформульована
            # прямо (немає названого суб'єкта дії чи конкретного наслідку) —
            # формальна ввічливість/нейтральність робить її важчою для
            # прямої фактчекінгової фальсифікації, ніж відкриту погрозу.
            #
            # Ризик хибних спрацювань контролюється тим, що вимагається
            # ЗБІГ УСІХ ТРЬОХ компонентів у вузькому вікні — саме собою
            # "але" чи "обережність" ніде не тригерить.
            {
                'name': 'VEILED_THREAT',
                'score': 0.55,
                'min_hits': 1,
                'patterns': [
                    r'(власна справа|власний вибір|ваше право|це ваш вибір|ніхто не заперечує.{1,20}права).{1,80}(але|проте|однак|тим не менш|водночас).{1,80}(обережн\w*|не.{0,15}дивуватис[ья].{1,20}наслідк\w*|готуйтесь? до наслідк\w*|наслідки (будуть|можуть|не забаряться)|доведеться (пожалкувати|відповідати|платити))',
                    # самодостатні ідіоми — настільки специфічні, що не
                    # потребують сусіднього блоку "визнання права", ризик
                    # хибного спрацювання низький через саму рідкісність фрази
                    r'(не кажіть,? що (вас|ми)( вас)? не попереджали)',
                    r'(потім не дивуйтеся|потім не дивуватися)',
                    r'(час покаже,?\s*чи.{1,30}було\s+(мудрим|правильним|виваженим))',
                
                    r'(your (own )?(business|right|choice)|no one (disputes|questions) your right).{1,80}(but|however|that said|nevertheless).{1,80}(be careful|caution|should\w*n?\'?t be surprised.{1,20}consequences?|consequences? (will|may|are coming)|will (regret|have to answer|pay))',
                    r'(don\'t say (you|we) (weren\'t|werent) warned)',
                    r'(time will tell (if|whether) (that|this) was (wise|the right (call|decision)))',
],
            },
        {
            'name': 'TOTALITARIAN_INCITEMENT',
            'score': 0.80,
            'min_hits': 1,
            'patterns': [
                # Маркування ворогів
                r'(ворогами народу|ворог народу|вороги нації)',
                r'(enemies? of the people|enemy of the nation|traitors? of the people)',
                r'(агенти.{1,20}(ворожої|іноземної).{1,20}пропаганди)',
                r'(agents? of.{1,20}(hostile|foreign).{1,20}propaganda)',
                # Позасудова розправа
                r'(відповідальність на місці|розправа на місці|суд на місці)',
                r'(held accountable on the spot|peoples? justice|street justice)',
                r'(оголошені ворогами|оголосимо ворогами)',
                r'(declared enemies?|will be declared traitors?)',
                # Заклики до блокування інститутів
                r'(блокуйте.{1,40}(суди|будівл|редакц|університет))',
                r'(blockade.{1,40}(courts?|buildings?|newsrooms?|universities?))',
                r'(народні дружини|народний трибунал)',
                r'(peoples? militia|peoples? tribunal|vigilante squads?)',
                # Ультиматум без третього варіанту
                r'(або з нами.{1,30}або проти народу)',
                r'(або з народом.{1,30}або поза законом)',
                r'(either with us.{1,30}or (against|enemy))',
                # Це не обговорюється
                r'(це не обговорюється|не підлягає обговоренню|не питаємо дозволу)',
                r'(this is not up for (discussion|debate)|we (dont) ask permission)',
                # Ліквідація інститутів
                r'(ліквідувати (суди|пресу|університети|школи) як інститут)',
                r'(eliminate (courts?|press|universities?) as an institution)',
                r'(не зупинимося.{1,60}(не буде закрито|не зникне|не ліквідовано))',
                r'(will not stop.{1,60}(closed|gone|eliminated))',
            ],
        }
        ]

    # ================================================================
    # ATTRIBUTION SHIELD v1.0
    # Розрізняємо авторський голос і чужу мову.
    # Маніпулятивний патерн у цитаті — це репортаж про маніпуляцію,
    # а не маніпуляція самого тексту.
    #
    # Три рівні атрибуції (з різними множниками):
    #   AUTHOR     ×1.0  — авторська позиція, пряма мова тексту
    #   ATTRIBUTED ×0.45 — непряма мова ("organization said that...")
    #   QUOTED     ×0.25 — пряма цитата (в лапках)
    #
    # Логіка: якщо після знайденого патерну більшість контексту
    # знаходиться всередині attribution-зони — знижуємо вагу.
    # ================================================================

    # Маркери що починають attributed speech (непряма мова)
    _ATTRIBUTION_VERBS = re.compile(
        r'\b('
        r'said|told|stated|noted|wrote|argued|warned|stressed|urged|added|'
        r'described|explained|called|claimed|insisted|suggested|emphasized|'
        r'declared|announced|confirmed|reported|according to|'
        # Ukrainian
        r'сказав|сказала|сказали|заявив|заявила|заявили|зазначив|зазначила|'
        r'повідомив|повідомила|написав|написала|стверджує|стверджують|'
        r'підкреслив|підкреслила|наголосив|наголосила|описав|описала|'
        r'назвав|назвала|закликав|закликала|додав|додала|пояснив|пояснила|'
        r'за словами|за даними|за твердженням|згідно з'
        r')\b',
        re.IGNORECASE
    )

    # Відкриваючі лапки (всі варіанти що зустрічаються в текстах)
    _OPEN_QUOTES  = re.compile(r'["\u201c\u00ab\u2018«]')
    _CLOSE_QUOTES = re.compile(r'["\u201d\u00bb\u2019»]')

    @staticmethod
    def _inside_direct_quote(before: str) -> bool:
        """True, якщо кінець `before` лежить усередині незакритої прямої цитати
        в межах поточного абзацу. Апострофи (', ’, ʼ) ігноруються."""
        seg = before[before.rfind('\n') + 1:]
        if seg.rfind('\u00ab') > seg.rfind('\u00bb'):       # « ... »
            return True
        if seg.rfind('\u201c') > seg.rfind('\u201d'):       # “ ... ”
            return True
        if seg.count('"') % 2 == 1:                           # "..."
            return True
        return False

    def _get_attribution_weight(self, text: str, match_start: int) -> float:
        """
        Визначає множник для патерну знайденого на позиції match_start.

        Алгоритм:
        1. Якщо позиція всередині прямої цитати (непарні лапки) → QUOTED (×0.25)
        2. Якщо у вікні 120 символів до позиції є attribution verb → ATTRIBUTED (×0.45)
        3. Інакше → AUTHOR (×1.0)
        """
        before = text[:match_start]

        # ── Перевірка QUOTED: чи стоїть збіг усередині прямої цитати ──
        # v1.1 (01.10.2026): парність лапок рахується ЛОКАЛЬНО (в межах
        # поточного абзацу), а не по всьому тексту до збігу. Раніше
        # `open_count > close_count` по всій статті ламалася від будь-якого
        # апострофа U+2019 («Claude’s», «суб’єктності»), який входить у
        # _CLOSE_QUOTES: close_count завищувався, і ВСІ наступні цитати
        # отримували вагу автора (x1.0). Знайдено на статті, де
        # цитата Anthropic «...лише ми маємо право...» стояла в «» і мала
        # б отримати x0.25, але отримала x1.0 (PREEMPTIVE_MONOPOLY).
        if self._inside_direct_quote(before):
            return 0.25  # всередині прямої цитати

        # ── Перевірка ATTRIBUTED: attribution verb у вікні 120 символів ──
        # Беремо 120 символів до позиції і шукаємо attribution verb.
        # 120 символів = ~1-1.5 речення — достатньо щоб зловити
        # "Amnesty International said in a statement that..."
        window = before[-120:] if len(before) > 120 else before
        if self._ATTRIBUTION_VERBS.search(window):
            return 0.45  # непряма мова

        return 1.0  # авторська позиція

    # ── SPECIFICITY SHIELD (для MANUFACTURED_CONSENSUS) ──────────────────
    # "Більшість дослідників вважають" — анонімний тиск, якщо джерело не
    # назване; але якщо поруч є конкретне ім'я (Інглгарт, Шафір) чи рік
    # дослідження — це легітимне наукове цитування, не маніпуляція.
    _NAMED_SOURCE_TOKEN = re.compile(r'[А-ЯІЇЄ][а-яіїєʼ\'\-]{2,}')
    _YEAR_TOKEN = re.compile(r'\b(19|20)\d{2}\b')

    def _has_named_source_nearby(self, original_text: str, start: int, end: int,
                                   window: int = 160) -> bool:
        """
        Шукає власну назву (не на початку речення) або рік дослідження у вікні
        навколо спрацювання. Працює на ОРИГІНАЛЬНОМУ (не lowercase) тексті —
        великі літери є єдиним сигналом власної назви, який ми маємо.
        """
        lo = max(0, start - window)
        hi = min(len(original_text), end + window)
        before = original_text[lo:start]
        after = original_text[end:hi]

        for chunk in (before, after):
            for m in self._NAMED_SOURCE_TOKEN.finditer(chunk):
                prefix = chunk[:m.start()].rstrip()
                # Якщо перед словом НЕ кінець речення — це власна назва
                # посеред речення (Інглгарт), а не просто перша літера
                # нового речення після крапки.
                if prefix and prefix[-1] not in '.!?':
                    return True
            if self._YEAR_TOKEN.search(chunk):
                return True
        return False

    def analyze(self, text: str) -> Dict:
        if len(text) < 30:
            return {
                'manipulation_score': 0.0,
                'manipulation_patterns': [],
                'manipulation_verdict': 'INSUFFICIENT_TEXT',
            }

        text_lower = text.lower()
        total_score = 0.0
        matched_patterns = []

        for ps in self.pattern_sets:
            weighted_hits = 0.0   # сума ваг (враховує attribution)
            raw_hits = 0          # кількість знайдених патернів (для min_hits)
            hit_snippets = []

            for pattern in ps['patterns']:
                m = re.search(pattern, text_lower, re.IGNORECASE)
                if m:
                    raw_hits += 1
                    weight = self._get_attribution_weight(text_lower, m.start())
                    if ps['name'] == 'MANUFACTURED_CONSENSUS' and \
                       self._has_named_source_nearby(text, m.start(), m.end()):
                        weight *= 0.3  # назване джерело поруч — не анонімний тиск
                    weighted_hits += weight
                    hit_snippets.append((m.group(0)[:60], weight))

            # min_hits перевіряємо по raw_hits (знайдено чи ні),
            # але score множимо на середню attribution weight.
            # Це дозволяє: патерн знайдено (raw) але вага знижена (attribution).
            if raw_hits >= ps['min_hits']:
                avg_weight = weighted_hits / raw_hits
                pattern_score = ps['score'] * avg_weight
                total_score += pattern_score

                # Додаємо лише ті сніпети де attribution weight >= 0.45
                # (не показуємо в UI цитати що "тягнуть" вниз)
                authored_snippets = [
                    snippet for snippet, w in hit_snippets if w >= 0.45
                ]
                matched_patterns.append({
                    'name': ps['name'],
                    'hits': raw_hits,
                    'attribution_weight': round(avg_weight, 2),
                    'examples': authored_snippets[:2] or [hit_snippets[0][0]],
                })

        manipulation_score = min(1.0, total_score)

        # SELF_DOCUMENTATION_CONTEXT (14.09.2026): та сама евристика, що вже
        # в preemptive_monopoly_slots.py — щільність метамовних маркерів
        # (текст ПРО прийом, а не ІНСТАНЦІЯ прийому). Незалежний від
        # бектик-фіксу вище сигнал: спрацьовує навіть якщо приклад
        # процитовано без бектиків/лапок узагалі (переказ своїми словами).
        # НЕ вайтліст — м'яке зниження ваги, той самий принцип, що й
        # ATTRIBUTION_SHIELD: сигнал не зникає, лише синус довіри до нього
        # нижчий, коли контекст явно документаційний.
        _META_MARKERS = (
            r'риторичн\w*|прийом\w*|патерн\w*|маркер\w*|конструкці\w*|'
            r'формулюванн\w*|цитат\w*|приклад\w*|детектор\w*|слот\w*|'
            r'ілюстраці\w*|наприклад|\bregex\b|\bscorer\b'
        )
        meta_count = len(set(re.findall(_META_MARKERS, text_lower, re.IGNORECASE)))
        if meta_count >= 3 and manipulation_score > 0:
            manipulation_score = round(manipulation_score * 0.15, 3)

        # Verdict
        if manipulation_score >= 0.75:
            verdict = 'PSYCHOLOGICAL_WEAPON'
        elif manipulation_score >= 0.50:
            verdict = 'HIGH_MANIPULATION'
        elif manipulation_score >= 0.25:
            verdict = 'MANIPULATION_PRESENT'
        elif manipulation_score > 0:
            verdict = 'MILD_INFLUENCE'
        else:
            verdict = 'CLEAN'

        return {
            'manipulation_score': round(manipulation_score, 3),
            'manipulation_patterns': matched_patterns,
            'manipulation_verdict': verdict,
        }
