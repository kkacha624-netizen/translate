import unittest

from translate.public_eval import first_pair, paired


class Public(unittest.TestCase):
    def test_alignment(self):
        self.assertEqual(
            first_pair("Title\n\nIt is 1.5. More.", "題\n\n1.5です。次です。"),
            ("It is 1.5.", "1.5です。"),
        )
        self.assertIsNone(first_pair("Title\n\nTwo. Sentences.", "題\n\n一文。"))

    def test_pairing(self):
        self.assertEqual(
            paired([1, 2, 3], [1, 2, 3], [1, 2, 3], [2, 8, 5], [4, 7, 5]), [1, 1, 1, 1]
        )
        for ids in ([], [1], [2, 1], [1, 1]):
            with self.assertRaises(ValueError):
                paired([1, 2], ids, [1, 2], [1, 2], [2, 3])
        with self.assertRaises(ValueError):
            paired([], [], [], [], [])

    def test_direction_and_nonfinite(self):
        from translate.public_eval import compare

        ids = [1, 2, 3]
        summary = compare(ids, ids, ids, [3.0, 2.0, 4.0], [2.0, 2.0, 2.0], lower=True)
        self.assertEqual(summary["wins"], 2)
        self.assertEqual(summary["delta"], -1)
        self.assertEqual(summary["ties"], 1)
        with self.assertRaises(ValueError):
            compare([1], [1], [1], [0.0], [float("nan")])
        with self.assertRaises(ValueError):
            compare([1], [1], [1], [0.0], [])

    def test_published_summary(self):
        import json
        from pathlib import Path

        report = json.loads(
            Path("evaluation/public-results.json").read_text(encoding="utf8")
        )
        self.assertEqual(report["n"], 181)
        self.assertEqual(report["secondary"]["n"], 108)
        self.assertEqual(len(report["secondary"]["comet_by_agency"]), 3)
        for n, metrics in [
            (report["n"], [report["comet"], report["bpc"]]),
            (report["secondary"]["n"], report["secondary"]["comet_by_agency"]),
        ]:
            for metric in metrics:
                self.assertEqual(sum(metric[k] for k in ("wins", "losses", "ties")), n)
                self.assertAlmostEqual(
                    metric["high"] - metric["baseline"], metric["delta"], delta=0.000002
                )
                self.assertLessEqual(metric["ci95"][0], metric["ci95"][1])
