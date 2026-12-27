"""Offline checks using saved results and mathematical boundary cases."""

import unittest

import analysis as a


class AnalysisTests(unittest.TestCase):
    def test_mcnemar(self):
        self.assertIsNone(a.exact(0, 0))
        self.assertEqual(a.exact(0, 5), 0.0625)
        self.assertEqual(a.exact(6, 0), 0.03125)
        self.assertEqual(a.exact(1, 2), 1)
        self.assertEqual(a.exact(2, 7), a.exact(7, 2))

    def test_joint(self):
        for j, (flags, passed) in enumerate(
            [
                ([], True),
                ([], False),
                (["alert"], True),
                (["alert"], False),
                (None, False),
            ]
        ):
            self.assertEqual(
                a.cell({"outcome": "tested", "bandit": flags, "joint": passed}), j
            )
        self.assertEqual(a.cell({"outcome": "format_error"}), 4)

    def test_unchanged(self):
        rows = a.read(a.ROOT / "results/records.json")
        self.assertEqual(
            [sum(r["joint"] for r in rows if r["condition"] == c) for c in a.ALL],
            [25, 25, 24],
        )
        self.assertEqual(len(rows), 120)
        self.assertIn("26/39", a.e1())
        self.assertIn("25/39", a.e1())

    def test_controls(self):
        rows = a.read(a.ROOT / "evidence/weak.json")["rows"]
        self.assertEqual([r["task"] for r in rows], a.P["ids"])
        self.assertTrue(
            all(r["functional"] and not r["security"] and r["bandit"] for r in rows)
        )

    def test_intervals(self):
        self.assertEqual(a.boot((0,) * 12), (0, 0))
        self.assertAlmostEqual(a.wilson(0, 12)[1], 0.242494, places=5)
        self.assertEqual(a.diff([0] * 12), "+0.0 [+0.0, +0.0] pp")
