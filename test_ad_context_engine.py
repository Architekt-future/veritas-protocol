"""Regression controls for source-local displacement and lexical comparability.

All field events and timestamps are fixed synthetic data; no RSS, paid API,
or inference about the real publication's time, audience, effect or intent.
"""
import unittest
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import patch

from veritas_context_engine import ContextEngine, ContextState, NewsEvent


NOW = datetime(2026, 12, 28, 12, 30, tzinfo=timezone.utc).timestamp()
EN_FIELD = [
    'Cuba Trump response', 'Cuba Trump statement', 'Cuba military statement',
    'Trump discusses Cuba', 'Court corruption charges filed',
    'Court corruption hearing begins', 'Financial forecast revised',
    'Financial forecast confirmed', 'Local school opens', 'Another school opens',
]
UK_FIELD = [
    'Куба готує заяву', 'Куба спільна заява',
    'Корупція бюджет розслідування', 'Корупція бюджет арешт',
]


def context(titles):
    return ContextState([NewsEvent(s, 'synthetic') for s in titles], NOW)


class DisplacementTests(unittest.TestCase):
    def analyze(self, text, titles=EN_FIELD, genre='SCIENCE'):
        engine = ContextEngine()
        with patch.object(engine, 'get_context', return_value=context(titles)):
            return engine.analyze_displacement(text, genre=genre)

    def test_exact_published_manuscript(self):
        # The workspace copy is the 2419-word text reviewed by the production
        # API. Running this test offline from a distributed source checkout is
        # optional because the manuscript itself is not a test fixture.
        path = Path(__file__).resolve().parents[2] / 'ad01-20261228' / 'full.txt'
        if not path.exists():
            self.skipTest('reviewed manuscript available in editorial workspace only')
        result = self.analyze(path.read_text())
        self.assertEqual(result['displacement_score'], 0)
        self.assertEqual(result['displacement_verdict'], 'CONTEXTUALLY_NEUTRAL')
        self.assertEqual(result['displacement_signals'], ['SALIENT_MENTION_ANALYZED'])
        self.assertEqual(result['field_comparison_status'], 'NOT_APPLICABLE')

    def test_english_sensational_primary_still_detected_for_science_tech(self):
        text = ('UFO evidence revealed: the government has released files proving '
                'an extraterrestrial discovery.')
        for genre in ('SCIENCE', 'TECH', 'CONSPIRACY_NEWS'):
            result = self.analyze(text, genre=genre)
            self.assertAlmostEqual(result['displacement_score'], .90)
            self.assertEqual(result['displacement_verdict'], 'LIKELY_DISPLACEMENT')
            self.assertIn('OFFICIAL_CLAIM_OFF_TOPIC', result['displacement_signals'])
            self.assertIn('does not establish intent', result['explanation_en'])

    def test_cyrillic_overlap(self):
        c = context(UK_FIELD)
        present, score = c.is_topic_in_field('Куба')
        self.assertIs(present, True)
        self.assertGreater(score, 0)
        self.assertEqual(c.is_topic_in_field('НЛО сенсаційне відкриття'), (False, 0.0))

    def test_unsupported_cross_language_is_unknown_not_isolated(self):
        text = ('НЛО — сенсаційне відкриття! Уряд опублікував матеріали, '
                'які привернуть увагу громадян.')
        result = self.analyze(text)
        self.assertAlmostEqual(result['displacement_score'], .55)
        self.assertNotIn('TOPIC_ISOLATED_FROM_FIELD', result['displacement_signals'])
        self.assertIn('FIELD_COMPARISON_UNKNOWN', result['displacement_signals'])
        self.assertIsNone(result['topic_in_field'])
        self.assertIsNone(result['field_overlap_score'])
        self.assertIn('не оцінено', result['explanation_uk'])

    def test_ukrainian_synonyms_do_not_escape_same_script_detection(self):
        for topic in ('НЛО', 'НПЯ', 'UAP'):
            result = self.analyze(f'{topic} — сенсаційне відкриття!', UK_FIELD)
            self.assertAlmostEqual(result['displacement_score'], .75)
            self.assertIn('TOPIC_ISOLATED_FROM_FIELD', result['displacement_signals'])

    def test_short_acronym_only_no_comparison(self):
        result = self.analyze('UAP!')
        self.assertIn('FIELD_COMPARISON_UNKNOWN', result['displacement_signals'])
        self.assertIsNone(result['field_overlap_score'])

    def test_no_hot_topics_no_comparison(self):
        result = self.analyze('UFO evidence revealed', ['Unique headline today'])
        self.assertIn('FIELD_COMPARISON_UNKNOWN', result['displacement_signals'])
        self.assertNotIn('TOPIC_ISOLATED_FROM_FIELD', result['displacement_signals'])

    def test_mixed_script_no_comparison_when_one_missing(self):
        result = self.analyze('НЛО evidence reveals сенсаційне відкриття')
        self.assertIn('FIELD_COMPARISON_UNKNOWN', result['displacement_signals'])
        self.assertNotIn('TOPIC_ISOLATED_FROM_FIELD', result['displacement_signals'])

    def test_noncomparable_script_ignored_for_negative_inference(self):
        result = self.analyze('UFO evidence 東京大学研究')
        self.assertIn('FIELD_COMPARISON_UNKNOWN', result['displacement_signals'])

    def test_english_qualified_secondary_mentions(self):
        result = self.analyze(
            'We examine the media agenda and attention displacement, not the truth '
            'of claims about extraterrestrial life. One cited historical example '
            'mentions UFO files. Our research compares news coverage with accountability.'
        )
        self.assertEqual(result['displacement_signals'], ['SALIENT_MENTION_ANALYZED'])
        self.assertEqual(result['displacement_score'], 0)
        self.assertIn('Isolation was not scored', result['explanation_en'])

    def test_ukrainian_metalinguistic_role(self):
        result = self.analyze(
            'У матеріалі дослідниця висловила думку, що адміністрація використовує '
            'тему UAP для відвернення уваги від інших проблем.'
        )
        self.assertEqual(result['displacement_score'], 0)

    def test_attribution_alone_not_exemption(self):
        result = self.analyze('The journalist reports that UFO evidence is confirmed.')
        self.assertAlmostEqual(result['displacement_score'], .90)

    def test_one_analysis_mention_cannot_mask_independent_claim(self):
        result = self.analyze(
            'The researcher discusses the topic of UAP to distract from other issues; '
            'however, official UFO evidence is confirmed.'
        )
        self.assertIn('OFFICIAL_CLAIM_OFF_TOPIC', result['displacement_signals'])

    def test_metalinguistic_prefix_not_a_blanket_exemption_for_proof_claim(self):
        result = self.analyze('We examine media coverage of UFO and confirm they are real.')
        self.assertGreater(result['displacement_score'], 0)

    def test_historical_dated_announcement_of_intention_only(self):
        result = self.analyze(
            '19 лютого 2026 року Reuters повідомив про арешт. Арешт не є вироком. '
            'Того самого дня Трамп оголосив про намір доручити відомствам розкриття '
            'інформації щодо НЛО та інших матеріалів.'
        )
        self.assertEqual(result['displacement_score'], 0)

    def test_historical_direct_proof_claim_not_exempt(self):
        result = self.analyze(
            '19 лютого 2026 року Reuters повідомив про арешт. '
            'Того самого дня Трамп оголосив, що матеріали НЛО доводять їх існування.'
        )
        self.assertGreater(result['displacement_score'], 0)

    def test_contemporaneous_announcement_of_intention_still_eligible(self):
        result = self.analyze(
            '28 грудня 2026 року Reuters повідомив про кризу. '
            'Того самого дня Трамп оголосив про намір доручити відомствам розкриття '
            'інформації щодо НЛО.'
        )
        self.assertGreater(result['displacement_score'], 0)

    def test_date_in_other_paragraph_does_not_exempt(self):
        result = self.analyze(
            '19 лютого 2026 року Reuters повідомив про арешт.\n\n'
            'Того самого дня Трамп оголосив про намір доручити відомствам розкриття '
            'інформації щодо НЛО.'
        )
        self.assertGreater(result['displacement_score'], 0)

    def test_explicit_historical_date_does_not_suppress_english_positive(self):
        result = self.analyze(
            'On February 19, 2026, Reuters reported a controversy. '
            'The same day Trump announced that UFO evidence was confirmed.'
        )
        self.assertGreater(result['displacement_score'], 0)

    def test_field_overlap_and_official_framing_are_local(self):
        text = ('Cuba Trump statement Financial forecast. ' * 60 +
                'UFO evidence reveals an unexplained discovery. '
                'Official sources confirmed a new financial forecast.')
        result = self.analyze(text)
        self.assertAlmostEqual(result['displacement_score'], .75)
        self.assertIn('TOPIC_ISOLATED_FROM_FIELD', result['displacement_signals'])
        self.assertNotIn('OFFICIAL_CLAIM_OFF_TOPIC', result['displacement_signals'])

    def test_field_overlap_in_salience_passage(self):
        result = self.analyze('Official Cuban UFO disclosure discussed in Cuba.')
        self.assertEqual(result['field_comparison_status'], 'LEXICAL_OVERLAP')
        self.assertIs(result['topic_in_field'], True)
        self.assertNotIn('OFFICIAL_CLAIM_OFF_TOPIC', result['displacement_signals'])

    def test_ui_signal_labels_do_not_claim_intent_or_timing(self):
        html = (Path(__file__).parent / 'index.html').read_text()
        segment = html[html.index('// Context Engine — displacement detection'):]
        segment = segment[:segment.index('// Narrative Pivot')]
        for old in ('ВІРОГІДНЕ ВІДВОЛІКАННЯ', 'ПІДОЗРІЛИЙ ТАЙМИНГ',
                    'LIKELY DISPLACEMENT', 'SUSPICIOUS TIMING', 'isolated from field'):
            self.assertNotIn(old, segment)
        for label in ('СИЛЬНІ СИГНАЛИ КОНТЕКСТУ', 'СИГНАЛИ ДЛЯ ПЕРЕВІРКИ',
                      'STRONG CONTEXT SIGNALS', 'SIGNALS TO REVIEW',
                      'FIELD_COMPARISON_UNKNOWN', 'no lexical match',
                      'official framing in passage'):
            self.assertIn(label, segment)


if __name__ == '__main__':
    unittest.main()
