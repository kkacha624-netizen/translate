"""Public abstract benchmark. Keep all inputs and hypotheses outside version control."""

import argparse
import hashlib
import json
import re
from pathlib import Path
from zipfile import ZipFile

from . import lean

ARCHIVE = "73d1510f7f04872605a57269615b8db4cc65d07ec1be524d6ebc1f7f94a35785"


def first_pair(english, japanese):
    en = re.split(r"(?<=[.!?])\s+(?=[A-Z])", " ".join(english.strip().splitlines()[2:]))
    ja = re.findall(r"[^。！？]+[。！？]", "".join(japanese.strip().splitlines()[2:]))
    if not en[0].strip() or len(en) != len(ja):
        return None
    return en[0].strip(), ja[0].strip()


def sample(path, agency=1):
    if hashlib.sha256(path.read_bytes()).hexdigest() != ARCHIVE:
        raise ValueError("unexpected ParaNatCom release")
    pairs = []
    with ZipFile(path) as z:
        for filename in sorted(z.namelist()):
            if "/abstracts/" not in filename or not filename.endswith(".txt"):
                continue
            target = filename.replace("/abstracts/", f"/abstracts-ja-{agency}/")
            if target not in z.namelist():
                continue
            pair = first_pair(
                z.read(filename).decode(),
                z.read(target).decode(),
            )
            if pair:
                pairs.append(
                    {
                        "pmid": int(Path(filename).stem),
                        "source": pair[0],
                        "reference": pair[1],
                    }
                )
    if len(pairs) != {1: 181, 2: 121, 3: 130}[agency] or len(
        {p["pmid"] for p in pairs}
    ) != len(pairs):
        raise ValueError("unexpected sample")
    return pairs


def paired(ids, left, right, a, b):
    rows = [[i, [x, y]] for i, x, y in zip(left, a, b, strict=True)]
    result = lean([ids, [right, rows]], "paired")
    if not result:
        raise ValueError("incomplete or misaligned pairs")
    return result


def generate_public(archive, work):
    from .glossary import Glossary
    from .model import high_quality, local_model
    from .quality import generate

    pairs = sample(archive)
    inputs = [{"source": p["source"]} for p in pairs]
    glossary = Glossary(Path("examples/terms.tsv").read_text(encoding="utf8"))
    for name, model in [
        ("baseline", lambda texts: local_model(Path(".model/m2m"), texts)),
        ("high", high_quality(Path(".model/m2m"))),
    ]:
        texts, kept = generate(inputs, model, glossary)
        data = [
            {"pmid": p["pmid"], "text": t} for p, t in zip(pairs, texts, strict=True)
        ]
        (work / f"{name}.json").write_text(
            json.dumps(data, ensure_ascii=False), encoding="utf8"
        )
        print(name, len(data), kept, flush=True)


def compare(ids, left, right, before, after, *, lower=False):
    import math

    import numpy as np

    if not all(math.isfinite(x) for x in [*before, *after]):
        raise ValueError("non-finite score")
    scale = 1_000_000
    a, b = ([round(x * scale) for x in values] for values in (before, after))
    delta, up, down, tied = paired(ids, left, right, a, b)
    diff = np.asarray(b, dtype=np.int64) - np.asarray(a, dtype=np.int64)
    if int(diff.sum()) != delta or len(ids) != up + down + tied:
        raise ValueError("verified total mismatch")
    rng = np.random.default_rng(2026)
    draws = rng.choice(diff, size=(10000, len(ids)), replace=True).mean(axis=1) / scale
    return {
        "baseline": round(sum(a) / len(ids) / scale, 6),
        "high": round(sum(b) / len(ids) / scale, 6),
        "delta": round(delta / len(ids) / scale, 6),
        "ci95": [round(float(x), 6) for x in np.quantile(draws, [0.025, 0.975])],
        "wins": down if lower else up,
        "losses": up if lower else down,
        "ties": tied,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("archive", type=Path)
    parser.add_argument("work", type=Path)
    args = parser.parse_args()
    args.work.mkdir(parents=True, exist_ok=True)
    generate_public(args.archive, args.work)
