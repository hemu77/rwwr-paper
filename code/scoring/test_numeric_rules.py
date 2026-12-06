import unittest
from numeric_rules import baselines

class NumericRules(unittest.TestCase):
    def test_archive_change_and_disappearance(self):
        value = lambda c,a: baselines(c,a)["question_blind_current_minus_archived"]
        self.assertEqual(value("bay 8: count 34","bay 8: count 29"),"34")
        self.assertEqual(value("bay 8: count 34","bay 8: count 33"),"34")
        self.assertIsNone(value("bay 8", "bay 8: count 34"))

    def test_first_line_and_wrong_subject_are_not_magic(self):
        out=baselines("Report\n7 seats; 11 lamps","7 seats; 10 lamps")
        self.assertEqual(out["first_numeric_current"],"7")
        self.assertIsNone(out["first_numeric_in_first_line"])
        self.assertEqual(out["question_blind_current_minus_archived"],"11")
