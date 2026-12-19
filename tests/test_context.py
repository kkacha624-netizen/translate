import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from translate.cli import translate
from translate.context import restore
from translate.glossary import Glossary


class Context(unittest.TestCase):
    def test_sentence(self):
        with TemporaryDirectory() as folder:
            src = Path(folder) / "src"
            src.mkdir()
            (src / "main.tex").write_text(
                r"The encoder uses $x$ as shown in \ref{fig:a}."
            )

            def predict(texts):
                self.assertEqual(texts, ["The ZX101Z uses ZX102Z as shown in ZX103Z."])
                return ["ZX101ZはZX102Zを使う（図ZX103Z）。"]

            out = Path(folder) / "ja"
            translate(src, out, predict, glossary=Glossary("encoder\tエンコーダ"))
            self.assertEqual(
                (out / "main.tex").read_text(),
                r"エンコーダは$x$を使う（図\ref{fig:a}）。",
            )

    def test_invalid_markers(self):
        slots = [(False, ["$x$", "", None]), (True, ["encoder", "", "エンコーダ"])]
        guesses = [
            "ZX101ZのZX102Z",
            "ZX101Zの",
            "ZX102ZのZX101Z",
            "ZX101ZとZX101Z",
            "ZX101ZはZX102ZとZX103Z",
            "ZX101Z%ZX102Z",
            "ZX101Z ZX102Z",
        ]
        self.assertEqual(
            restore([(slots, s) for s in guesses]), ["$x$のエンコーダ"] + [None] * 6
        )
