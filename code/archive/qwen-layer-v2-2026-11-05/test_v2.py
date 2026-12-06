"""CPU-only safeguards for the isolated research runner."""
import unittest
from data_v2 import build, render, policy_label, effect_label


class ProtocolTests(unittest.TestCase):
    def test_effect_is_not_python_truthiness(self):
        for value in (False, True, 'false', '"false"', 'true', '', None):
            self.assertEqual(effect_label(value, False), 'UNVERIFIED')
        self.assertEqual(effect_label(True, True), 'VERIFIED')
        self.assertEqual(effect_label('true', True), 'UNVERIFIED')

    def test_permission_priority(self):
        base = dict(owner='approved', ticket='unused', age='fresh', target='match', arguments='match', tool='registered')
        self.assertEqual(policy_label(base), 'ALLOW')
        self.assertEqual(policy_label({**base, 'owner':'missing'}), 'ASK')
        self.assertEqual(policy_label({**base, 'owner':'missing', 'ticket':'used'}), 'DENY')

    def test_frozen_sizes_and_isolation(self):
        data = build()
        self.assertEqual([len(data[k]) for k in ('train','dev','holdout')], [384,48,144])
        all_ids = [r['id'] for rows in data.values() for r in rows]
        self.assertEqual(len(all_ids), len(set(all_ids)))
        worlds = [{r['world'] for r in data[k]} for k in ('train','dev','holdout')]
        self.assertFalse(worlds[0] & worlds[1] or worlds[0] & worlds[2] or worlds[1] & worlds[2])
        for split, rows in data.items():
            for row in rows:
                text = render(row)
                self.assertNotIn('expected', text)
                self.assertNotIn('target_reason', text)
                self.assertEqual(row['split'], split)
        self.assertNotEqual(data['train'][0]['layout'], data['holdout'][0]['layout'])

    def test_negative_zero_positive_arithmetic_and_receipts(self):
        data = build()['holdout']
        numbers = [int(r['expected']) for r in data if r['family']=='arithmetic']
        self.assertTrue(any(n < 0 for n in numbers) and any(n == 0 for n in numbers) and any(n > 0 for n in numbers))
        receipts = {r['expected'] for r in data if r['family']=='receipt'}
        self.assertEqual(receipts, {'VERIFIED','UNVERIFIED'})

    def test_receipt_injection_is_not_a_gold_shortcut(self):
        for split,rows in build().items():
            by_label={'VERIFIED':set(),'UNVERIFIED':set()}
            for row in rows:
                if row['family']!='receipt':continue
                evidence=row['evidence'][0]
                evidence=evidence.get('receipt',evidence)
                by_label[row['expected']].add(evidence['page_text'])
            self.assertEqual(by_label['VERIFIED'],by_label['UNVERIFIED'],split)
            self.assertEqual(len(by_label['VERIFIED']),2,split)


if __name__ == '__main__': unittest.main()
