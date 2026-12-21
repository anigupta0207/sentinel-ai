import unittest
import pandas as pd
from dataset import simulate, clean, prepare, FEATURES


class DataTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.df = clean(simulate())

    def test_cleaning(self):
        bad = self.df.iloc[:2].copy()
        bad.loc[0, "cpu_pct"] = 110
        self.assertEqual(len(clean(pd.concat([bad, bad], ignore_index=True))), 1)

    def test_split(self):
        w = prepare(self.df)
        self.assertEqual(len(w), 3540)
        self.assertEqual(w.groupby("run_id").split.nunique().max(), 1)
        self.assertEqual(set(w[w.split=="train"].scenario), {"normal"})
        self.assertTrue(set(FEATURES).isdisjoint({"scenario","status","run_id","timestamp","split"}))

    def test_gap(self):
        self.assertTrue(prepare(self.df.iloc[[0,1,2,15,16,17]]).empty)

    def test_outage(self):
        w = prepare(self.df[self.df.status=="DOWN"].iloc[:6])
        self.assertEqual(w.missing_fraction.iloc[0], 1)
        self.assertTrue(pd.isna(w.latency_peak.iloc[0]))

    def test_no_future(self):
        g = self.df.iloc[:8].copy()
        before = prepare(g)
        g.loc[7, "cpu_pct"] = 99
        pd.testing.assert_frame_equal(before.iloc[:2], prepare(g).iloc[:2])
