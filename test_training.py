import unittest
import numpy as np
from train import choose_threshold, evaluate


class TrainingTests(unittest.TestCase):
    def test_threshold(self):
        self.assertAlmostEqual(choose_threshold([0,0,1,1],np.array([.1,.2,.6,.8])),.6)

    def test_confusion(self):
        result = evaluate([True, False, True, False], [True, True, False, False])
        self.assertEqual(result["f1"], .5)
        self.assertEqual(result["fn"], 1)

    def test_no_alerts(self):
        self.assertEqual(evaluate([False, True], [False, False])["precision"], 0)
