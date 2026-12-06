import copy
import unittest
from agreement import VIEWS, draw, run, stats

def sample():
    label={"natural":True,"views":{v:({"decision":"absent","text":None} if v=="remove" else {"decision":"span","text":"14"}) for v in VIEWS}}
    rows=[{"id":str(i),**{k:copy.deepcopy(label) for k in ("gold","a","b")}} for i in range(20)]
    return {"annotators":[{"family":"A","revision":"r1"},{"family":"B","revision":"r1"}],"lineages":rows,
            "judgments":[str(i) for i in range(11)]}

class AgreementTests(unittest.TestCase):
    def test_disagreements_not_conditioned_away(self):
        p=sample(); p["lineages"][1]["a"]["views"]["control"]["text"]="13"
        p["lineages"][2]["b"]["views"].pop("remove")
        r=run(p,"s"); self.assertEqual(r["counts"]["retained"],18)
        self.assertEqual(r["pre_filter_pairs"]["gold_a"]["exact"],79)
        self.assertEqual(r["pre_filter_pairs"]["gold_a"]["kappa"],1)
        self.assertEqual(r["pre_filter_pairs"]["gold_b"]["missing"],1)
        self.assertTrue({"1","2"}<=set(r["audit_key"]["lineage_ids"]))
        self.assertEqual(len(r["audit_key"]["random_lineages"]),3)
        self.assertEqual(len(r["audit_key"]["output_ids"]),2)
    def test_degenerate_agreement_not_one(self):
        self.assertIsNone(stats([(("absent",None),("absent",None))],1)["kappa"])
        self.assertIsNone(stats([],1)["kappa"])
    def test_categorical_disagreement(self):
        self.assertEqual(stats([(("span","1"),("absent",None)),(("absent",None),("span","2"))],2)["kappa"],-1)
    def test_order_invariance(self):
        p=sample(); before=run(p,"s")["audit_key"]; p["lineages"].reverse(); p["judgments"].reverse()
        self.assertEqual(before,run(p,"s")["audit_key"])
    def test_design_mismatch_and_uncertainty(self):
        p=sample()
        for k in ("gold","a","b"):
            p["lineages"][0][k]["views"]["remove"]={"decision":"span","text":"99"}
        p["lineages"][1]["a"]["natural"]=False
        self.assertEqual(run(p,"s")["counts"]["dropped"],2)
    def test_reject_same_family_and_duplicate_id(self):
        p=sample(); p["annotators"][1]["family"]=" a "
        with self.assertRaises(ValueError):run(p,"s")
        p=sample();p["judgments"].append("0")
        with self.assertRaises(ValueError):run(p,"s")
if __name__=="__main__": unittest.main()
