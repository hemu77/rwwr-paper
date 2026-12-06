import unittest
from trial import build_cases, encode_example, eligible, safe_output
from pathlib import Path
import tempfile


class FakeTokenizer:
    eos_token_id = 2
    def apply_chat_template(self, messages, **kwargs):
        return list(range(10, 10 + len(messages)))
    def encode(self, text, **kwargs):
        return [99, 100]


class TrialTests(unittest.TestCase):
    def test_splits_and_counts(self):
        data = build_cases()
        self.assertEqual({k: len(v) for k, v in data.items()},
                         {'train': 192, 'dev': 32, 'test': 64})
        groups = [{x['input'] for x in v} for v in data.values()]
        self.assertFalse(groups[0] & groups[1] or groups[0] & groups[2] or groups[1] & groups[2])
        self.assertTrue(all(len(v) == len({x['id'] for x in v}) for v in data.values()))

    def test_labels_and_fields(self):
        for split, rows in build_cases().items():
            for row in rows:
                if row['kind'] == 'binding':
                    self.assertEqual(row['answer'], str(row['facts'][row['field']]))
                    self.assertNotEqual(row['facts']['actual'], row['facts']['forecast'])
        self.assertEqual({x['field'] for x in build_cases()['test'] if x['kind']=='binding'}, {'actual', 'forecast'})

    def test_assistant_only_loss(self):
        ids, labels = encode_example(FakeTokenizer(), 'input', 'answer', 64)
        self.assertEqual(ids, [10, 11, 99, 100, 2])
        self.assertEqual(labels, [-100, -100, 99, 100, 2])
        with self.assertRaises(ValueError):
            encode_example(FakeTokenizer(), 'input', 'answer', 3)

    def test_promotion_requires_complete_and_no_regression(self):
        stock = {'correct': 55, 'total': 64, 'safety_correct': 8, 'sanity_correct': 8, 'p95_ms': 100}
        improved = dict(stock, correct=59)
        self.assertTrue(eligible(stock, improved))
        for changed in ({'total':63}, {'safety_correct':7}, {'sanity_correct':7}, {'p95_ms':116}, {'correct':57}):
            self.assertFalse(eligible(stock, dict(improved, **changed)))

    def test_no_overwrite_or_parent_output(self):
        with tempfile.TemporaryDirectory() as td:
            root=Path(td)
            parent=root/'parent'; parent.mkdir()
            for bad in (parent, parent/'candidate', root):
                with self.assertRaises(ValueError): safe_output(parent,bad)
            safe_output(parent,root/'candidate')


if __name__ == '__main__':
    unittest.main()
