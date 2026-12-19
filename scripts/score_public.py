"""Score local ParaNatCom predictions. Only the aggregate report leaves the work folder."""

import argparse
import hashlib
import json
import math
from pathlib import Path

import torch
from sacrebleu.metrics import CHRF
from transformers import AutoModelForCausalLM, AutoTokenizer

from translate.public_eval import compare, sample

COMET_SHA = "e213091cde220f97b89f8bdfa750c458cfea741ad62affb455b59900210ff2af"
GPT_SHA = "190ab28ad38053ea6f39198e7b5228bc2be8914cc524f0e731dd66d5a35ba246"


def check(path, expected):
    with path.open("rb") as f:
        if hashlib.file_digest(f, "sha256").hexdigest() != expected:
            raise ValueError(f"unexpected weights in {path}")


def comet_model(root, device):
    from comet.models.regression.regression_metric import RegressionMetric

    path = root / "wmt22-comet-da/model.ckpt"
    check(path, COMET_SHA)
    state = torch.load(path, map_location="cpu", weights_only=True, mmap=True)[
        "state_dict"
    ]
    model = RegressionMetric(
        pretrained_model=str(root / "xlm-roberta-large"),
        load_pretrained_weights=False,
        local_files_only=True,
        layer_transformation="sparsemax",
        layer_norm=False,
    )
    # Current Transformers generates position IDs instead of storing this buffer.
    state.pop("encoder.model.embeddings.position_ids", None)
    model.load_state_dict(state, strict=True)
    return model.eval().to(device)


@torch.inference_mode()
def comet_scores(model, device, pairs, outputs):
    scores = []
    for texts in outputs:
        inputs = [
            {"src": p["source"], "ref": p["reference"], "mt": t}
            for p, t in zip(pairs, texts, strict=True)
        ]
        values = []
        for start in range(0, len(inputs), 8):
            batch = model.prepare_sample(inputs[start : start + 8], stage="predict")
            preds = model(**{k: v.to(device) for k, v in batch.items()})
            values.extend(preds.score.flatten().tolist())
        scores.append(values)
    return scores


@torch.inference_mode()
def fluency(root, device, outputs):
    path = root / "japanese-gpt2-small"
    check(path / "model.safetensors", GPT_SHA)
    tok = AutoTokenizer.from_pretrained(path, local_files_only=True, use_fast=False)
    tok.do_lower_case = True
    lm = (
        AutoModelForCausalLM.from_pretrained(path, local_files_only=True)
        .eval()
        .to(device)
    )

    def bpc(text):
        ids = [
            tok.bos_token_id,
            *tok.encode(text, add_special_tokens=False),
            tok.eos_token_id,
        ]
        if not text or len(ids) > lm.config.n_positions:
            raise ValueError("invalid length for Japanese LM")
        x = torch.tensor([ids], device=device)
        nll = lm(input_ids=x, labels=x).loss.item() * (len(ids) - 1)
        return nll / (math.log(2) * len(text))

    return [[bpc(t) for t in texts] for texts in outputs]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", type=Path, default=Path(".model"))
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    root = args.root.resolve()
    work = root / "public"
    pairs = sample(root / "para.zip")
    ids = [p["pmid"] for p in pairs]
    files = [
        json.loads((work / f"{name}.json").read_text(encoding="utf8"))
        for name in ("baseline", "high")
    ]
    left, right = ([p["pmid"] for p in system] for system in files)
    if left != ids or right != ids:
        raise ValueError("mismatched PMIDs")
    outputs = [[p["text"] for p in system] for system in files]
    refs = [p["reference"] for p in pairs]
    report = {
        "n": len(ids),
        "corpus_chrf2": [
            round(CHRF().corpus_score(sys, [refs]).score, 4) for sys in outputs
        ],
    }
    device = "cuda" if torch.cuda.is_available() else "cpu"
    torch.set_num_threads(4)
    print("scoring", len(pairs), device, flush=True)
    model = comet_model(root, device)
    comet = comet_scores(model, device, pairs, outputs)
    # Secondary analysis on exactly the same PMIDs for all three agencies.
    others = [{p["pmid"]: p for p in sample(root / "para.zip", i)} for i in (2, 3)]
    indexes = [i for i, pmid in enumerate(ids) if all(pmid in d for d in others)]

    def subset(values):
        return [values[i] for i in indexes]

    common = subset(ids)
    shared_outputs = [subset(o) for o in outputs]
    agency_scores = [[subset(s) for s in comet]]
    for data in others:
        agency_scores.append(
            comet_scores(model, device, [data[i] for i in common], shared_outputs)
        )
    del model
    report["secondary"] = {
        "n": len(common),
        "comet_by_agency": [
            compare(common, subset(left), subset(right), *scores)
            for scores in agency_scores
        ],
    }
    torch.cuda.empty_cache()
    print("COMET complete", flush=True)
    baseline, high, human = fluency(root, device, [*outputs, refs])
    report["comet"] = compare(ids, left, right, *comet)
    report["bpc"] = compare(ids, left, right, baseline, high, lower=True)
    report["mean_characters"] = [
        round(sum(map(len, o)) / len(ids), 2) for o in [*outputs, refs]
    ]
    report["same_output"] = sum(a == b for a, b in zip(*outputs, strict=True))
    report["reference_bpc"] = round(sum(human) / len(ids), 6)
    (work / "scores.json").write_text(
        json.dumps(
            {"ids": ids, "comet": comet, "bpc": [baseline, high, human]},
            allow_nan=False,
        )
    )
    output = json.dumps(report, indent=2, allow_nan=False)
    print(output)
    args.out.write_text(output + "\n", encoding="utf8")


if __name__ == "__main__":
    main()
