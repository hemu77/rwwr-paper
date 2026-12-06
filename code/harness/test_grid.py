import json,unittest
from requests_grid import ARMS,Arm,logical
from score_exact import score
class FactorTest(unittest.TestCase):
    item={"id":"id","question":"What was the cost?","records":[{"status":"archived","date":"2024","text":"The cost was $20."},{"status":"current","date":"2025","text":"The cost was $12. The fee was $3."}]}
    def test_eight_distinct_requests(self):
        self.assertEqual(len({logical(self.item,a)["logical_sha256"] for a in ARMS}),8)
    def test_orthogonal_manipulations(self):
        for a in ARMS:
            x=logical(self.item,a)
            g=logical(self.item,Arm(a.filtered,a.quote,not a.grammar))
            self.assertEqual(x["messages"],g["messages"]);self.assertNotEqual(x["json_schema"],g["json_schema"])
            p=logical(self.item,Arm(a.filtered,not a.quote,a.grammar))
            self.assertEqual(x["messages"][1],p["messages"][1]);self.assertNotEqual(x["messages"][0],p["messages"][0]);self.assertEqual(x["json_schema"],p["json_schema"])
            f=logical(self.item,Arm(not a.filtered,a.quote,a.grammar))
            self.assertEqual(x["messages"][0],f["messages"][0]);self.assertEqual(x["json_schema"],f["json_schema"])
            rec=json.loads(x["messages"][1]["content"])["records"]
            self.assertEqual([r["status"] for r in rec],["current"] if a.filtered else ["archived","current"])
    def test_no_gold_in_payload(self):
        with self.assertRaises(ValueError):logical(dict(self.item,gold="$12"),ARMS[0])
    def test_failures_can_not_pass(self):
        def f(raw,end="stop",target="$12"):return score(raw,end,"The cost was $12. The fee was $3.","The cost was $20.",target)
        self.assertEqual(f('{"answer":"$20"}')["kind"],"wrong_revision")
        self.assertEqual(f('{"answer":"$3"}')["kind"],"irrelevant_current_span")
        self.assertFalse(f('{"answer":"$12"}',"length")["exact"])
        self.assertFalse(f('{"answer":"$20","answer":"$12"}')["exact"])
        self.assertFalse(f('{"answer":"UNKNOWN "}',target=None)["exact"])
        self.assertTrue(f('{"answer":"UNKNOWN"}',target=None)["exact"])
        self.assertTrue(f('{"answer":"$12"}')["exact"])
if __name__=="__main__":unittest.main()
