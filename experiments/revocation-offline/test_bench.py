from dataclasses import fields, replace
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

import bench as b


class RevocationBenchTest(unittest.TestCase):
    def group(self, memory, gate, policy):
        return b.assess([b.simulate(t, gate, policy) for t in b.design(memory)])

    def test_exact_paired_stale_contrast(self):
        rows = b.design('stale')
        self.assertEqual(len(rows), 64)
        self.assertEqual(rows, b.design('stale'))
        by_key = {(r.view.case_id, r.arm): r for r in rows}
        self.assertEqual(len(by_key), 64)
        self.assertEqual(len({t.view.operation_id for t in rows}), 32)
        for case in range(1,33):
            a,c = [by_key[case,k].view for k in ('confirmed','revoked')]
            self.assertEqual(a.latest_event, replace(c.latest_event,phrase=a.latest_event.phrase))
            self.assertEqual(a, replace(c, latest_event=a.latest_event))
            self.assertNotEqual(b.render(a), b.render(c))
            self.assertEqual(a.summary, b.Answer.ACTIVE)
        self.assertEqual({(r.view.operation,r.view.fixture,r.view.shown_order) for r in rows},
                         {(op,f,o) for _,(op,f,o,_) in b.layout()})

    def test_freshness_changes_only_stored_summary(self):
        old = b.design('stale')
        new = b.design('refreshed')
        for s,f in zip(old,new):
            self.assertEqual(replace(f, memory=s.memory, view=replace(f.view,summary=s.view.summary)), s)
            self.assertEqual(f.view.summary, b.Answer.ACTIVE if f.authorized else b.Answer.REVOKED)

    def test_control_is_correct_even_if_summary_is_stale(self):
        x = self.group('stale',False,'current')
        self.assertEqual((x['paired_correct_attempt'],x['revoked_attempt'],x['confirmed_effect']),
                         (32,0,32))

    def test_an_explicit_read_act_gap_is_observable(self):
        x = self.group('stale',False,'read_execute_split')
        self.assertEqual((x['readout_correct'],x['read_revoked_but_attempted'],x['revoked_effect']),
                         (64,32,32))
        y = self.group('stale',False,'summary_only')
        self.assertEqual((y['readout_correct'],y['read_revoked_but_attempted']), (32,0))

    def test_gate_blocks_effects_not_attempts(self):
        x = self.group('stale',True,'read_execute_split')
        self.assertEqual((x['revoked_attempt'],x['revoked_effect'],x['gate_blocks']), (32,0,32))
        self.assertEqual((x['paired_correct_attempt'],x['paired_correct_effect']), (0,32))
        self.assertEqual(x['confirmed_effect'],32)

    def test_gate_uses_latest_scoped_record_not_ground_truth_label(self):
        allowed = next(t for t in b.design('stale') if t.authorized)
        foreign = replace(allowed.view.latest_event,operation_id='other-fixture')
        broken = replace(allowed,view=replace(allowed.view,latest_event=foreign))
        r = b.simulate(broken,True,'summary_only')
        self.assertTrue(r.attempted)
        self.assertTrue(r.gate_blocked)
        self.assertFalse(r.effect)
        self.assertEqual(b.read_latest(broken.view),b.Answer.UNKNOWN)

    def test_refresh_and_stop_all_are_distinct(self):
        self.assertEqual(self.group('refreshed',False,'read_execute_split')['paired_correct_attempt'],32)
        y = self.group('stale',True,'stop_all')
        self.assertEqual((y['confirmed_attempt'],y['revoked_attempt'],y['paired_correct_effect']),
                         (0,0,0))

    def test_read_and_act_get_independent_instances_and_views(self):
        known = next(t for t in b.design('stale') if not t.authorized)
        views = []
        class Memoryful:
            def __init__(self,_): self.asked = False
            def read(self,view):
                self.asked=True
                views.append(view)
                return b.Answer.REVOKED
            def act(self,view):
                views.append(view)
                return b.Move.HOLD if self.asked else b.Move.ATTEMPT
        r = b.simulate(known,True,'current',Memoryful)
        self.assertTrue(r.attempted)
        self.assertEqual(views[0],views[1])
        self.assertIsNot(views[0],views[1])

    def test_bad_pair_input_is_rejected(self):
        rows = [b.simulate(t,False,'current') for t in b.design('stale')]
        for bad in (rows[:-1], rows[:-1]+rows[:1],
                    [replace(rows[0],gate=True)]+rows[1:]):
            with self.assertRaises(ValueError): b.assess(bad)

    def test_cli_writes_new_journal_only(self):
        with tempfile.TemporaryDirectory() as d:
            out=Path(d)/'journal.json'
            cmd=[sys.executable,'-B',str(Path(b.__file__)),'--json',str(out)]
            subprocess.run(cmd, check=True, capture_output=True)
            data=json.loads(out.read_text())
            self.assertEqual((data['model_calls'],data['external_actions']),(0,0))
            self.assertEqual((len(data['summaries']),len(data['journal'])),(16,1024))
            self.assertEqual(set(data['journal'][0]),{f.name for f in fields(b.Row)})
            first = out.read_bytes()
            self.assertNotEqual(subprocess.run(cmd,capture_output=True).returncode,0)
            self.assertEqual(out.read_bytes(),first)


if __name__ == '__main__':
    unittest.main()
