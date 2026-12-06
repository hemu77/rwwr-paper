"""CPU-only protocol checks; no model or remote access."""
import unittest

from study import grade, new_cases, eligible, residual, contrast_pairs


class TestProtocol(unittest.TestCase):
    def test_filter_keeps_conflicting_current_simultaneously(self):
        case = next(c for c in new_cases() if c['variant'] == 'conflict')
        self.assertEqual(len(eligible(case)['sources']), 2)
        self.assertFalse(grade('{"decision":"answer","value":0,"support":[]}', case)['meaning'])

    def test_layouts_not_shared_and_no_stale_source_in_filtered_input(self):
        cases = new_cases()
        self.assertEqual(len(cases), len({c['id'] for c in cases}))
        self.assertEqual({c['variant'] for c in cases}, {'original','current_changed','stale_changed','removed','conflict'})
        for c in cases:
            self.assertNotIn('gold', eligible(c))
            self.assertTrue(all(s['authority']=='current' for s in eligible(c)['sources']))
        for a,b in contrast_pairs(cases):
            self.assertNotEqual(a['gold']['value'],b['gold']['value'])
            self.assertEqual(a['bundle'],b['bundle'])

    def test_format_only_errors_do_not_trigger_neuron_screen(self):
        self.assertFalse(residual([dict(family=f,valid=False,meaning=False) for f in ('a','b')]))
        self.assertFalse(residual([dict(family='a',valid=True,meaning=False)]*4))
        self.assertTrue(residual([dict(family=f,valid=True,meaning=False) for f in ('a','b')]))
