"""Paired, reference-based evaluation using the production translation pipeline."""

import argparse
import csv
import json
import re
from pathlib import Path
from tempfile import TemporaryDirectory

from . import lean
from .cli import translate
from .glossary import Glossary
from .model import high_quality, local_model, ollama


def matches(pattern, text):
    return re.search(pattern, re.sub(r"\s+", "", text)) is not None


def counts(hits):
    result = lean(hits, "score")
    if not result:
        raise ValueError("empty evaluation")
    return result


def evaluate(cases, predictions):
    from sacrebleu.metrics import CHRF

    hits = [
        (matches(row["term"], text), matches(row["relation"], text))
        for row, text in zip(cases, predictions, strict=True)
    ]
    terms, relations, n = counts(hits)
    refs = [row["reference"] for row in cases]
    score = CHRF(char_order=6, word_order=0, beta=2, whitespace=False).corpus_score(
        predictions, [refs]
    )
    return {
        "sentences": n,
        "chrF2": round(score.score, 3),
        "terms": terms,
        "relations": relations,
    }, hits


def generate(cases, predict, glossary):
    with TemporaryDirectory() as folder:
        root = Path(folder)
        src = root / "source"
        src.mkdir()
        names = [f"{i:03d}.tex" for i in range(len(cases))]
        for name, row in zip(names, cases, strict=True):
            (src / name).write_text(row["source"], encoding="utf8")
        _, _, kept = translate(src, root / "out", predict, glossary=glossary)
        return [
            (root / "out" / name).read_text(encoding="utf8") for name in names
        ], kept


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--ollama", default="translategemma:12b")
    parser.add_argument("--high-quality", action="store_true")
    parser.add_argument("--model", type=Path, default=Path(".model/m2m"))
    args = parser.parse_args()
    with Path("evaluation/cases.tsv").open(encoding="utf8") as f:
        cases = list(csv.DictReader(f, delimiter="\t"))
    if len(cases) != 24 or len({c["source"] for c in cases}) != len(cases):
        raise ValueError("expected 24 unique inputs")
    for case in cases:
        for key in ("term", "relation"):
            if not matches(case[key], case["reference"]):
                raise ValueError(f"invalid reference pattern: {case}")
    glossary = Glossary(Path("examples/terms.tsv").read_text(encoding="utf8"))
    results = {}
    for name, predict in [
        ("m2m100", lambda t: local_model(args.model, t)),
        ("high-quality", high_quality(args.model))
        if args.high_quality
        else (args.ollama, lambda t: ollama(args.ollama, t)),
    ]:
        texts, kept = generate(cases, predict, glossary)
        scores, hits = evaluate(cases, texts)
        print(name, scores, flush=True)
        results[name] = {
            "scores": scores,
            "unchanged_fragments": kept,
            "outputs": [
                {"id": i, "text": text, "term": a, "relation": b}
                for i, (text, (a, b)) in enumerate(zip(texts, hits, strict=True), 1)
            ],
        }
    args.out.write_text(
        json.dumps(results, ensure_ascii=False, indent=2) + "\n", encoding="utf8"
    )


if __name__ == "__main__":
    main()
