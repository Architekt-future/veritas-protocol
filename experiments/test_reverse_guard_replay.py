"""Replay only the reverse guard from app.py; no Flask, database, or LLM."""

import ast
from pathlib import Path
import re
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


def includes_reason(node):
    return any(isinstance(child, ast.Constant) and child.value == REASON
               for child in ast.walk(node))


def reverse_guard(function_name, init_names):
    function, = [node for node in TREE.body
                 if isinstance(node, ast.FunctionDef) and node.name == function_name]
    for node in ast.walk(function):
        for body in (getattr(node, 'body', None), getattr(node, 'orelse', None)):
            if not isinstance(body, list):
                continue
            for i, stmt in enumerate(body):
                if not isinstance(stmt, ast.If):
                    continue
                direct_reasons = [item for item in stmt.body
                                  if isinstance(item, ast.Expr) and includes_reason(item)]
                if direct_reasons:
                    initializers = body[i-len(init_names):i]
                    assert [assign_name(n) for n in initializers] == init_names
                    support, = [n for n in body[:i]
                                if assign_name(n) == '_has_manip_or_axiom']
                    return compile_nodes([support, *initializers, stmt])
    raise AssertionError(f'Could not locate reverse guard in {function_name}')


MODULES = compile_nodes([n for n in TREE.body if assign_name(n) in {
    'MODULE_WEIGHTS', 'ESCALATION_WORTHY_MODULES',
}])
ORACLE = reverse_guard('oracle', ['_wt2', '_first_line2', '_claimed_clean2'])
SYNTHESIS = reverse_guard('witness_synthesis', ['_claimed_clean'])


def replay(endpoint, modules, verdict, body, scores):
    payload = {'witness_text': verdict + '\n\n' + body}
    synth = {'witness_verdict': verdict, 'witness_text': body}
    reasons = []
    diagnostics = dict(scores)
    env = dict(response_payload=payload, synth=synth, triggered_modules=modules,
               active_modules=modules, _raw_verdict=verdict,
               is_en=verdict in {'CLEAN', 'RHETORIC'}, data={'diagnostics': diagnostics},
               _oracle_override_reasons=reasons, _synth_override_reasons=reasons,
               _strip_fabrication_denial=lambda text, **_: (text, []),
               _FABRICATION_DENIAL_PATTERNS_EN=re.compile(r'(?!)'),
               _FABRICATION_DENIAL_PATTERNS_UK=re.compile(r'(?!)'),
               print=lambda *_: None)
    exec(MODULES, env)
    exec(ORACLE if endpoint == 'oracle' else SYNTHESIS, env)
    if endpoint == 'oracle':
        verdict, _, body = payload['witness_text'].partition('\n\n')
        return verdict, body, reasons
    return synth['witness_verdict'], synth['witness_text'], reasons


class ReverseGuardReplay(unittest.TestCase):
    def test_explicitly_addressed_weak_signal_still_replaces_rationale(self):
        for endpoint in ('oracle', 'synthesis'):
            with self.subTest(endpoint=endpoint):
                body = ('Детектор claim_gap спрацював. Твердження в тексті має '
                        'пряму атрибуцію; цей сигнал не змінює оцінку.')
                verdict, after, reasons = replay(
                    endpoint, ['claim_gap'], 'ЧИСТО', body, {'claim_gap_score': .07})
                self.assertEqual(verdict, 'РИТОРИКА')
                self.assertNotIn(body, after)
                self.assertEqual(reasons, [REASON])

    def test_ignored_substantial_signal_still_triggers(self):
        for endpoint in ('oracle', 'synthesis'):
            with self.subTest(endpoint=endpoint):
                result = replay(endpoint, ['manipulation'], 'CLEAN',
                                'Nothing to flag.', {'manipulation_score': .75})
                self.assertEqual(result[0], 'RHETORIC')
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

    def test_reverse_rule_leaves_non_clean_label_alone(self):
        for endpoint in ('oracle', 'synthesis'):
            with self.subTest(endpoint=endpoint):
                self.assertEqual(replay(endpoint, ['claim_gap'], 'RHETORIC', 'Sample.', {}),
                                 ('RHETORIC', 'Sample.', []))


if __name__ == '__main__':
    unittest.main()
