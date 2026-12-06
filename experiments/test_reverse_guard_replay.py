"""Replay only the reverse guard from app.py; no Flask, database, or LLM."""

import ast
from pathlib import Path
import unittest

SOURCE = Path(__file__).resolve().parents[1] / 'app.py'
TREE = ast.parse(SOURCE.read_bytes(), filename=str(SOURCE))
REASON = 'reverse_ignored_trigger'


def compile_nodes(nodes):
    return compile(ast.Module(body=nodes, type_ignores=[]), str(SOURCE), 'exec')


def assign_name(node):
    if (isinstance(node, ast.Assign) and len(node.targets) == 1
            and isinstance(node.targets[0], ast.Name)):
        return node.targets[0].id
    return None


def find_guard(function_name, reason):
    function, = [node for node in TREE.body
                 if isinstance(node, ast.FunctionDef) and node.name == function_name]
    for node in ast.walk(function):
        for body in (getattr(node, 'body', None), getattr(node, 'orelse', None)):
            if not isinstance(body, list):
                continue
            for i, stmt in enumerate(body):
                if not isinstance(stmt, ast.If):
                    continue
                if any(isinstance(item, ast.Expr) and any(
                        isinstance(child, ast.Constant) and child.value == reason
                        for child in ast.walk(item)) for item in stmt.body):
                    return body, i
    raise AssertionError(f'Could not locate {reason} in {function_name}')


def reverse_guard(function_name, init_names):
    body, i = find_guard(function_name, REASON)
    initializers = body[i-len(init_names):i]
    assert [assign_name(n) for n in initializers] == init_names
    support, = [n for n in body[:i] if assign_name(n) == '_has_manip_or_axiom']
    return compile_nodes([support, *initializers, body[i]])


def synthesis_central_guard():
    body, i = find_guard('witness_synthesis', 'central_claim_contradicted')
    _, start = find_guard('witness_synthesis', REASON)
    return compile_nodes(body[start+1:i+1])


MODULES = compile_nodes([n for n in TREE.body if assign_name(n) in {
    'MODULE_WEIGHTS', 'ESCALATION_WORTHY_MODULES',
}])
ORACLE = reverse_guard('oracle', ['_wt2', '_first_line2', '_claimed_clean2'])
SYNTHESIS = reverse_guard('witness_synthesis', ['_claimed_clean'])
CENTRAL_SYNTHESIS = synthesis_central_guard()
HELPERS = compile_nodes([n for n in TREE.body if isinstance(n, ast.FunctionDef)
                         and n.name in {'_with_witness_note', '_reverse_guard_note'}])


def replay(endpoint, modules, verdict, body, scores, *, synth_extra=None, details=False):
    payload = {'witness_text': verdict + '\n\n' + body}
    synth = {'witness_verdict': verdict, 'witness_text': body, **(synth_extra or {})}
    reasons = []
    diagnostics = dict(scores)
    env = dict(response_payload=payload, synth=synth, triggered_modules=modules,
               active_modules=modules, _raw_verdict=verdict,
               is_en=verdict in {'CLEAN', 'RHETORIC'}, data={'diagnostics': diagnostics},
               _oracle_override_reasons=reasons, _synth_override_reasons=reasons,
               print=lambda *_: None)
    exec(MODULES, env)
    exec(HELPERS, env)
    exec(ORACLE if endpoint == 'oracle' else SYNTHESIS, env)
    if endpoint == 'oracle':
        verdict, _, body = payload['witness_text'].partition('\n\n')
        return verdict, body, reasons
    exec(CENTRAL_SYNTHESIS, env)
    if details:
        return synth, reasons
    return synth['witness_verdict'], synth['witness_text'], reasons


class ReverseGuardReplay(unittest.TestCase):
    def test_weak_signal_preserves_rationale_and_appends_system_note(self):
        for endpoint in ('oracle', 'synthesis'):
            with self.subTest(endpoint=endpoint):
                body = ('Детектор claim_gap спрацював. Твердження в тексті має '
                        'пряму атрибуцію; цей сигнал не змінює оцінку.')
                verdict, after, reasons = replay(
                    endpoint, ['claim_gap'], 'ЧИСТО', body, {'claim_gap_score': .07})
                self.assertEqual(verdict, 'РИТОРИКА')
                self.assertTrue(after.startswith(body + '\n\n'))
                self.assertIn('Примітка системи:', after)
                self.assertIn('claim_gap', after)
                self.assertNotIn('проігнорував', after)
                self.assertEqual(reasons, [REASON])

    def test_ignored_substantial_signal_still_triggers(self):
        for endpoint in ('oracle', 'synthesis'):
            with self.subTest(endpoint=endpoint):
                result = replay(endpoint, ['manipulation'], 'CLEAN',
                                'Nothing to flag.', {'manipulation_score': .75})
                self.assertEqual(result[0], 'RHETORIC')
                self.assertTrue(result[1].startswith('Nothing to flag.\n\n'))
                self.assertIn('System note:', result[1])
                self.assertEqual(result[2], [REASON])

    def test_changing_score_alone_does_not_change_this_guard(self):
        for endpoint in ('oracle', 'synthesis'):
            with self.subTest(endpoint=endpoint):
                self.assertEqual(
                    replay(endpoint, ['manipulation'], 'CLEAN', 'Sample.',
                           {'manipulation_score': .01}),
                    replay(endpoint, ['manipulation'], 'CLEAN', 'Sample.',
                           {'manipulation_score': .99}),
                )

    def test_no_trigger_preserves_clean(self):
        for endpoint in ('oracle', 'synthesis'):
            with self.subTest(endpoint=endpoint):
                self.assertEqual(replay(endpoint, [], 'CLEAN', 'Sample.', {}),
                                 ('CLEAN', 'Sample.', []))

    def test_synthesis_preserves_attested_explanation_and_visible_adjustment_reason(self):
        actual, reasons = replay(
            'synthesis', ['claim_gap', 'axiom'], 'CLEAN', 'Analysis.', {},
            synth_extra={'adjustment_reason': 'Original adjustment.',
                         'triggered_explanation': {'claim_gap': 'Addressed.', 'absent': 'Excluded.'}},
            details=True,
        )
        self.assertEqual(reasons, [REASON])
        self.assertTrue(actual['adjustment_reason'].startswith('Original adjustment.\n\n'))
        self.assertIn('System note:', actual['adjustment_reason'])
        self.assertEqual(actual['triggered_explanation'], {'axiom': '', 'claim_gap': 'Addressed.'})

    def test_synthesis_central_contradiction_works_without_a_detector(self):
        actual, reasons = replay(
            'synthesis', [], 'CLEAN', 'Analysis.', {},
            synth_extra={'central_checkable_claim': 'All six items were counted.',
                         'central_claim_vs_evidence': 'contradicted'},
            details=True,
        )
        self.assertEqual(reasons, ['central_claim_contradicted'])
        self.assertEqual(actual['witness_verdict'], 'RHETORIC')
        self.assertIn('All six items were counted.', actual['witness_text'])

    def test_blank_body_gets_one_clear_note(self):
        for endpoint in ('oracle', 'synthesis'):
            with self.subTest(endpoint=endpoint):
                verdict, body, reasons = replay(endpoint, ['claim_gap'], 'CLEAN', '', {})
                self.assertEqual(verdict, 'RHETORIC')
                self.assertTrue(body.startswith('System note:'))
                self.assertEqual(body.count('System note:'), 1)
                self.assertEqual(reasons, [REASON])

    def test_reverse_rule_leaves_non_clean_label_alone(self):
        for endpoint in ('oracle', 'synthesis'):
            with self.subTest(endpoint=endpoint):
                self.assertEqual(replay(endpoint, ['claim_gap'], 'RHETORIC', 'Sample.', {}),
                                 ('RHETORIC', 'Sample.', []))


if __name__ == '__main__':
    unittest.main()
