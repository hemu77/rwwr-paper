import unittest
from types import SimpleNamespace
import numpy as np
from align_export import compatible

class AlignmentTests(unittest.TestCase):
    def test_representation_must_match(self):
        a=SimpleNamespace(name='norm',tensor_type=0,shape=np.array([2]),data=np.zeros(2,np.float32))
        compatible(a,a)
        for changes in [{'name':'other'},{'tensor_type':1},{'shape':np.array([1,2])},{'data':np.zeros(3,np.float32)}]:
            b=SimpleNamespace(**{**a.__dict__,**changes})
            with self.assertRaises(ValueError):compatible(a,b)

if __name__=='__main__':unittest.main()
