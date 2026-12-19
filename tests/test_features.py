import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from translate import check, render
from translate.cli import translate
from translate.glossary import Glossary
from translate.pdf import approve


class Features(unittest.TestCase):
    def test_dictionary(self):
        glossary = Glossary(
            "network\tネットワーク\nneural network\tニューラルネットワーク"
        )
        with TemporaryDirectory() as tmp:
            src = Path(tmp) / "src"
            src.mkdir()
            out = Path(tmp) / "ja"
            (src / "main.tex").write_text(
                r"Neural NETWORK networking $network$ \ref{network}"
            )

            def predict(texts):
                self.assertEqual(texts, ["networking"])
                return ["通信"]

            translate(src, out, predict, glossary=glossary)
            self.assertEqual(
                (out / "main.tex").read_text(),
                r"ニューラルネットワーク 通信 $network$ \ref{network}",
            )

    def test_contract(self):
        rows = [(True, ["network", "誤訳", "回路"]), (False, ["$x$", "誤訳", "回路"])]
        self.assertEqual(render(rows), ["回路", "$x$"])
        self.assertFalse(check(rows, ["誤訳", "$x$"]))
        with self.assertRaises(ValueError):
            render([(True, ["x", "訳", r"訳\input{x}"])])

    def test_bad_dictionary(self):
        for data in ["a\t語\nA\t別", "a\t", "\t訳", "no tab", "a\t訳%"]:
            with self.assertRaises(ValueError):
                Glossary(data)

    def test_pdf_contract(self):
        approve(True, True, True, True)
        for i in range(4):
            flags = [True] * 4
            flags[i] = False
            with self.assertRaises(ValueError):
                approve(*flags)
