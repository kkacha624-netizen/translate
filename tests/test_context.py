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

    def test_clause_retry(self):
        with TemporaryDirectory() as folder:
            root = Path(folder)
            src = root / "src"
            src.mkdir()
            (src / "main.tex").write_text("The encoder predicts values using $x$.")
            calls = []

            def predict(texts):
                calls.extend(texts)
                return [
                    {
                        "The ZX101Z predicts values": "ZX101Zは値を予測する",
                        "using ZX101Z.": "ZX101Zを使う。",
                    }.get(s, "記号欠落")
                    for s in texts
                ]

            translate(
                src, root / "ja", predict, glossary=Glossary("encoder\tエンコーダ")
            )
            self.assertNotIn("The", calls)
            self.assertEqual(
                (root / "ja" / "main.tex").read_text(),
                "エンコーダは値を予測する $x$を使う。",
            )

    def test_sentence_end_is_not_prose(self):
        from translate.context import groups

        parts = list(groups([(True, ". Next sentence.", None)]))
        self.assertFalse(parts[0][0][0])
