import csv
import json
import unittest
from pathlib import Path
from unittest.mock import patch

from translate.model import gemma_prompt, ollama
from translate.quality import counts, evaluate, matches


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
        for entry in results.values():
            rows = entry["outputs"]
            self.assertEqual([row["id"] for row in rows], list(range(1, 25)))
            scores, hits = evaluate(cases, [row["text"] for row in rows])
            self.assertEqual(scores, entry["scores"])
            self.assertEqual(hits, [(row["term"], row["relation"]) for row in rows])
