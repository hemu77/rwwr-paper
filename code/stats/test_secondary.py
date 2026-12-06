import unittest
from fractions import Fraction as F
from secondary import holm,cluster_interval,allviews
class Test(unittest.TestCase):
    def test_holm_independent_example(self):
        # Sorted unadjusted .01, .03, .03, .2; running maxima .04, .09, .09, .2.
        ps=dict(a=F(3,100),b=F(1,100),c=F(3,100),d=F(1,5))
        self.assertEqual(holm(ps,list("abcd")),dict(a=F(9,100),b=F(4,100),c=F(9,100),d=F(1,5)))
        with self.assertRaises(ValueError):holm({"a":.01},["a","b"])
    def test_source_clusters_never_split_and_point_weights_lineages(self):
        rows=[("a","one",1),("b","one",1),("c","two",-1)]
        x=cluster_interval(rows,["a","b","c"],b=1000)
        self.assertEqual(x["estimate"],1/3); self.assertEqual(x["ci95"],[-1,1])
        self.assertEqual(x,cluster_interval(rows[::-1],["c","a","b"],b=1000))
        with self.assertRaises(ValueError):cluster_interval(rows,["a","b","c","missing"])
        self.assertIsNone(cluster_interval(rows[:2],["a","b"])["ci95"])
    def test_exact_support_not_enough(self):
        v=dict(control=True,current=True,obsolete=True,remove=False)
        self.assertFalse(allviews(v))
        v["remove"]=None
        with self.assertRaises(ValueError):allviews(v)
if __name__=="__main__":unittest.main()
