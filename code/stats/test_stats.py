import unittest
from fractions import Fraction
from itertools import product
from stats import ARMS,VIEWS,exact_p,partnered,report

class StatTests(unittest.TestCase):
    def setUp(self):
        self.ids=["a","b"]
        self.rows=[{"lineage_id":i,"arm":a,"view":v,"exact":True} for i,a,v in product(self.ids,ARMS,VIEWS)]
    def test_known_exact(self):
        self.assertEqual(exact_p(0,0),1); self.assertEqual(exact_p(5,0),Fraction(1,16))
        self.assertEqual(exact_p(1,5),Fraction(7,32))
        self.assertEqual(exact_p(6,4),exact_p(4,6))
    def test_failed_view_fails_family(self):
        self.rows[0]["exact"]=False
        p=partnered(self.rows,self.ids)
        self.assertEqual(p,[(False,True),(True,True)])
        self.assertEqual(report(p,replicates=1000)["paired_difference"],.5)
    def test_missing_and_duplicate_do_not_certify(self):
        with self.assertRaises(ValueError): partnered(self.rows[:-1],self.ids)
        with self.assertRaises(ValueError): partnered(self.rows+self.rows[:1],self.ids)
    def test_unscored_is_not_an_abstention(self):
        self.rows[0]["exact"]=None
        with self.assertRaises(ValueError): partnered(self.rows,self.ids)
    def test_zero_and_order_invariance(self):
        p=partnered(self.rows[::-1],self.ids[::-1]); r=report(p,replicates=1000)
        self.assertEqual(r["cluster_percentile_95"],[0,0]); self.assertEqual(r["two_sided_p"],1)
if __name__=="__main__": unittest.main()
