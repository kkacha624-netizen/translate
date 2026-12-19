import csv
import json
import unittest
from pathlib import Path
from unittest.mock import patch

from translate import lean
from translate.glossary import Glossary
from translate.model import Hybrid, academic, gemma_prompt, ollama
from translate.quality import counts, evaluate, generate, matches


class Quality(unittest.TestCase):
    def test_counts(self):
        self.assertEqual(
            counts([(True, False), (False, True), (False, True)]), [1, 2, 3]
        )
        with self.assertRaises(ValueError):
            counts([])

    def test_match(self):
        self.assertTrue(matches("重みを更新する。", "重み を 更新する。"))
        self.assertFalse(matches("誤差を減らす", "誤差が増える"))

    def test_prompt(self):
        prompt = gemma_prompt("The ZX101Z predicts the next token.")
        self.assertIn("Japanese", prompt)
        self.assertEqual(prompt.count("ZX101Z"), 1)
        self.assertTrue(prompt.endswith("The ZX101Z predicts the next token."))

    def test_evaluation(self):
        cases = [{"reference": "勾配が流れる", "term": "勾配", "relation": "勾配が流"}]
        scores, hits = evaluate(cases, ["勾配が流れる"])
        self.assertEqual(hits, [(True, True)])
        self.assertEqual(scores["chrF2"], 100.0)
        scores, hits = evaluate(cases, ["勾配を固定"])
        self.assertEqual(hits, [(True, False)])
        self.assertLess(scores["chrF2"], 100.0)
        with self.assertRaises(ValueError):
            evaluate(cases, [])

    def test_ollama_request(self):
        with patch("translate.model.http.client.HTTPConnection") as client:
            response = client.return_value.getresponse.return_value
            response.status = 200
            response.read.return_value = (
                b'{"done_reason":"length","response":"truncated"}'
            )
            self.assertEqual(list(ollama("translategemma:12b", ["A test."])), [""])
            client.assert_called_once_with("127.0.0.1", 11434, timeout=300)
            body = json.loads(client.return_value.request.call_args.args[2])
            self.assertNotIn("system", body)
            self.assertEqual(body["prompt"], gemma_prompt("A test."))
            self.assertEqual(body["options"]["temperature"], 0)
            client.return_value.close.assert_called_once()

    def test_published_scores(self):
        with Path("evaluation/cases.tsv").open(encoding="utf8") as stream:
            cases = list(csv.DictReader(stream, delimiter="\t"))
        self.assertEqual(len(cases), 24)
        results = json.loads(Path("evaluation/results.json").read_text(encoding="utf8"))
        hybrid = json.loads(Path("evaluation/hybrid.json").read_text(encoding="utf8"))
        self.assertEqual(hybrid["m2m100"], results["m2m100"])
        for entry in [*results.values(), hybrid["high-quality"]]:
            rows = entry["outputs"]
            self.assertEqual([row["id"] for row in rows], list(range(1, 25)))
            scores, hits = evaluate(cases, [row["text"] for row in rows])
            self.assertEqual(scores, entry["scores"])
            self.assertEqual(hits, [(row["term"], row["relation"]) for row in rows])

    def test_academic(self):
        self.assertEqual(
            academic("We train our model.", "弊社は当社のモデルを学習する。"),
            "我々は我々のモデルを学習する。",
        )
        self.assertEqual(academic("Our company", "当社"), "当社")
        self.assertEqual(academic("See ZX101Z", "製品の型番はZX101Z"), "")
        self.assertEqual(academic("See table", "表[数字]に示す。"), "")
        self.assertEqual(academic("Our results", "結果です。"), "結果です。")

    def test_high_quality(self):
        requests = []

        def second(texts):
            requests.extend(texts)
            return ["値はZX101Zです。" for _ in texts]

        predictor = Hybrid(
            lambda texts: ["脱落" if "ZX" in x else "自然な訳" for x in texts], second
        )
        cases = [{"source": "The value is $x$."}, {"source": "Another result."}]
        texts, kept = generate(cases, predictor, Glossary())
        self.assertEqual(kept, 0)
        self.assertEqual(texts, ["値は$x$です。", "自然な訳"])
        self.assertEqual(requests, ["The value is ZX101Z."])

    def test_lean_recovery(self):
        self.assertEqual(
            lean(
                [["a", ["本訳", "補完"]], ["b", ["?", "補完"]], ["c", ["", "危険%"]]],
                "recover",
            ),
            ["本訳", "補完", "c"],
        )

    def test_adjacent_slots(self):
        requests = []

        def primary(texts):
            requests.extend(texts)
            return ["ZX101Zに示す。" for _ in texts]

        predictor = Hybrid(primary, self.fail)
        cases = [{"source": r"Figure~\ref{fig:a} shows the result."}]
        texts, kept = generate(cases, predictor, Glossary("Figure\t図"))
        self.assertEqual(requests, ["ZX101Z shows the result."])
        self.assertEqual(texts, [r"図~\ref{fig:a}に示す。"])
        self.assertEqual(kept, 0)
