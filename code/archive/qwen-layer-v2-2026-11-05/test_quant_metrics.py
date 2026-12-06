import unittest
from analyze_quantized_layers import delta_metrics


class DeltaTests(unittest.TestCase):
    def test_identical_delta_is_preserved(self):
        d=delta_metrics([1,2,3],[1,2,3]);self.assertAlmostEqual(d['cosine_alignment'],1);self.assertEqual(d['relative_error'],0)

    def test_opposite_delta_is_not_improvement(self):
        d=delta_metrics([1,2],[-1,-2]);self.assertAlmostEqual(d['cosine_alignment'],-1);self.assertAlmostEqual(d['relative_error'],2)

    def test_zero_and_nonfinite(self):
        self.assertIsNone(delta_metrics([0,0],[0,0])['cosine_alignment'])
        with self.assertRaises(ValueError):delta_metrics([1],[float('nan')])


if __name__=='__main__':unittest.main()
