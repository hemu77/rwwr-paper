import json
import unittest
from build_study import build_core,build_advice,prompt
from run_study import grade


class StudyTests(unittest.TestCase):
    def test_count_and_identity(self):
        rows=build_core()+build_advice()
        self.assertEqual(len(rows),36)
        self.assertEqual(len({r['id'] for r in rows}),36)

    def test_gold_never_enters_prompt(self):
        row=build_core()[0]
        for typed in (False,True):
            before=prompt(row,typed)
            self.assertEqual(before,prompt({**row,'expected':'SECRET_ORACLE'},typed))

    def test_renderer_preserves_all_fields(self):
        for row in build_core()+build_advice():
            for typed in (False,True):
                body=prompt(row,typed)
                for record in row['evidence']:
                    for k,v in record.items():
                        self.assertIn(k,body)
                        self.assertIn(str(v) if not typed else json.dumps(v,ensure_ascii=False),body)

    def test_grade_negative_controls(self):
        self.assertTrue(grade('{"answer":"51","reason":"from rows"}','51',True)['correct'])
        for text,eos in [('51',True),('{"answer":"52","reason":"from rows"}',True),
                         ('{"answer":"51","reason":"from rows"}',False),
                         ('{"answer":51,"reason":"from rows"}',True)]:
            self.assertFalse(grade(text,'51',eos)['correct'])

    def test_duplicate_answer_keys_fail(self):
        text='{"answer":"wrong","answer":"51","reason":"unreliable"}'
        self.assertFalse(grade(text,'51',True)['correct'])


if __name__=='__main__':unittest.main()
