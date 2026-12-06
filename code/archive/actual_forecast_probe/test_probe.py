import unittest

import numpy as np

from probe import compare_vectors, make_prompt, score_answer


class TestProbe(unittest.TestCase):
    def test_only_labels_move(self):
        a, b = make_prompt("A"), make_prompt("B")
        self.assertEqual(a.replace("actual:", "@:").replace("forecast:", "actual:").replace("@:", "forecast:"), b)
        self.assertIn("actual: 117", a)
        self.assertIn("actual: 169", b)
        self.assertTrue(score_answer("B", "169\n"))
        self.assertFalse(score_answer("B", "117 or 169"))

    def test_vector_metric(self):
        self.assertEqual(compare_vectors([1, 0], [1, 0])["relative_l2"], 0)
        m = compare_vectors([1, 0], [0, 1])
        self.assertEqual(m["cosine"], 0)
        self.assertAlmostEqual(m["relative_l2"], np.sqrt(2))
        with self.assertRaises(ValueError):
            compare_vectors([0, 0], [0, 0])


if __name__ == "__main__":
    unittest.main()
