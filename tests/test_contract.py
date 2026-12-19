import unittest

from translate import check, render, split


class Contract(unittest.TestCase):
    def test_structure(self):
        fixed = " ".join(
            (
                r"$x^2$",
                r"\[x\]",
                r"\ref{fig:one}",
                r"\cite[p.2]{key}",
                r"\begin{figure}\includegraphics{a}\end{figure}",
                r"\begin{align}a &= b\end{align}",
                r"\label{eq:test}",
            )
        )
        parts = split("See results " + fixed)
        self.assertEqual("".join(x for _, x in parts), "See results " + fixed)
        rows = [(edit, [s, "結果を参照"]) for edit, s in parts]
        out = render(rows)
        self.assertEqual("".join(out), "結果を参照 " + fixed)
        self.assertTrue(check(rows, out))
        for bad in (
            out[:-1],
            out + ["余分"],
            list(reversed(out)),
            ["偽"] * len(out),
        ):
            self.assertFalse(check(rows, bad))

    def test_injection(self):
        rows = [
            (True, ["Text", t]) for t in ("", "Text!", "文%", "和\n文", r"文\input{x}")
        ]
        self.assertEqual(render(rows), ["Text"] * len(rows))
        self.assertFalse(check(rows, [pair[1] for _, pair in rows]))

    def test_unclosed(self):
        with self.assertRaises(ValueError):
            split("See $x")
