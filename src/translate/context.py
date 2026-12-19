"""Translate across inline TeX while keeping the original slots outside the model."""

import re
import sys
from dataclasses import dataclass

from . import lean, render
from .model import Hybrid

MARK = re.compile(r"ZX([0-9]+)Z")
INLINE = re.compile(
    r"\\(?:[a-zA-Z]*ref|cite[a-zA-Z]*|[a-zA-Z]*cite)\*?(?:\[.*?\])?\s*\{", re.S
)
END = re.compile(r"(?<=[.!?])(?=\s+[A-Z])")
NUM = re.compile(r"(?<!\d)718([0-9]{3})(?!\d)")


def restore(cases):
    payload = []
    for slots, text in cases:
        pieces = MARK.split(text)
        gaps = pieces[::2]
        ids = [
            int(x) - 101 if len(x) == 3 and int(x) >= 101 else 9999
            for x in pieces[1::2]
        ]
        if any(re.search(r"ZX|X\d{3}Z|718\d{3}|<unk>", gap, re.I) for gap in gaps):
            ids = []
        requests = [[[edit, [src, guess]], term] for edit, (src, guess, term) in slots]
        payload.append([requests, [ids, gaps]])
    return lean(payload, "context") if payload else []


def inline(s):
    return s.startswith((r"\(", "$")) and not s.startswith("$$") or INLINE.match(s)


def groups(parts):
    buf = []
    for edit, s, term in parts:
        if not edit and (
            re.search(r"\n\s*\n", s)
            or not (inline(s) or re.fullmatch(r"[\s.,;:!?()~/-]+", s))
        ):
            if buf:
                yield buf
                buf = []
            yield [(edit, s, term)]
            continue
        if (
            buf
            and buf[-1][1].endswith((".", "!", "?"))
            and (s.isspace() or s[:1].isupper())
        ):
            yield buf
            buf = []
        chunks = END.split(s) if edit and not term else [s]
        for i, chunk in enumerate(chunks):
            if i:
                yield buf
                buf = []
                space = chunk[: len(chunk) - len(chunk.lstrip())]
                if space:
                    buf.append((False, space, None))
                    chunk = chunk.lstrip()
            buf.append(
                (
                    edit
                    and (term is not None or bool(re.search("[a-zA-Z]{2}", chunk))),
                    chunk,
                    term,
                )
            )
    if buf:
        yield buf


@dataclass
class Unit:
    parts: list
    prompt: str = ""
    output: str | None = None

    def __post_init__(self):
        self.slots = []
        words = []
        for edit, s, term in self.parts:
            if term or (not edit and (inline(s) or s == "~")):
                words.append(f"ZX{101 + len(self.slots)}Z")
                self.slots.append((edit, [s, "", term]))
            else:
                words.append(s)
        self.raw = "".join(s for _, s, _ in self.parts)
        if (
            self.slots
            and any(e and not t for e, _, t in self.parts)
            and not re.search(r"ZX|718\d{3}", self.raw, re.I)
            and len(self.slots) < 100
        ):
            self.prompt = " ".join("".join(words).split())

    def retry(self):
        return MARK.sub(r"718\1", self.prompt)


def infer(predict, texts):
    unique = list(dict.fromkeys(texts))
    return dict(zip(unique, predict(unique) if unique else [], strict=True))


def contextualize(units, predict):
    pending = [u for u in units if u.prompt]
    attempts = [(predict, False), (predict, True)]
    if isinstance(predict, Hybrid):
        attempts = [(predict, False), (predict.backup, False), (predict.backup, True)]
    for model, retry in attempts:
        if not pending:
            break
        prompts = [u.retry() if retry else u.prompt for u in pending]
        bundles = [{} for _ in prompts]
        if isinstance(model, Hybrid):
            for i, prompt in enumerate(prompts):
                for block in re.findall(r"(?:ZX[0-9]{3}Z){2,}", prompt):
                    key = block[:6]
                    bundles[i][key] = block
                    prompts[i] = prompts[i].replace(block, key)
        translations = infer(model, prompts)
        cases = []
        for unit, prompt, bundle in zip(pending, prompts, bundles, strict=True):
            guess = translations[prompt].strip()
            if bundle:
                guess = MARK.sub(lambda m, bundle=bundle: bundle.get(m[0], m[0]), guess)
            if retry:
                guess = NUM.sub(r"ZX\1Z", guess)
            cases.append((unit.slots, guess))
        for unit, out in zip(pending, restore(cases), strict=True):
            if out is not None:
                unit.output = (
                    unit.raw[: len(unit.raw) - len(unit.raw.lstrip())]
                    + out
                    + unit.raw[len(unit.raw.rstrip()) :]
                )
        pending = [u for u in pending if u.output is None]

    return pending


def fragments(units, predict):
    remaining = [part for u in units if u.output is None for part in u.parts]
    guesses = infer(predict, (s for edit, s, term in remaining if edit and not term))
    rows = [(e, [s, guesses.get(s, ""), t]) for e, s, t in remaining]
    results = render(rows) if rows else []
    if isinstance(predict, Hybrid):
        missed = [
            i
            for i, ((e, s, t), out) in enumerate(zip(remaining, results, strict=True))
            if e and not t and out == s
        ]
        if missed:
            backup = infer(predict.backup, [remaining[i][1] for i in missed])
            sources = [remaining[i][1] for i in missed]
            recovered = lean([[s, [guesses[s], backup[s]]] for s in sources], "recover")
            for i, out in zip(missed, recovered, strict=True):
                results[i] = out
    outputs = iter(results)
    kept = 0
    for unit in units:
        if unit.output is not None:
            continue
        fragments = []
        for edit, s, _ in unit.parts:
            out = next(outputs)
            if edit and s == out:
                kept += 1
                print(f"Unchanged: {s[:100]!r}", file=sys.stderr)
            fragments.append(out)
        unit.output = "".join(fragments)
    total = sum(e for u in units for e, _, _ in u.parts)
    return total, kept


def clauses(unit):
    # Only cut in ordinary prose, never inside TeX or a registered expression.
    choices = []
    left = 0
    for i, (edit, s, term) in enumerate(unit.parts):
        if edit and not term:
            for match in re.finditer(
                r"(?i)(?<=,)\s+|\s+(?=(?:using|used|where|which|while|because|instead of|to prevent|although|with)\b)",
                s,
            ):
                pos = left + match.start()
                if min(pos, len(unit.raw) - pos) >= 8:
                    choices.append((abs(len(unit.raw) / 2 - pos), i, match.start()))
        left += len(s)
    if not choices:
        return [unit]
    _, i, j = min(choices)
    s = unit.parts[i][1]
    end = len(s) - len(s[j:].lstrip())
    return [
        Unit([*unit.parts[:i], (bool(re.search("[A-Za-z]{2}", s[:j])), s[:j], None)]),
        Unit(
            [
                (False, s[j:end], None),
                (bool(re.search("[A-Za-z]{2}", s[end:])), s[end:], None),
                *unit.parts[i + 1 :],
            ]
        ),
    ]


def translate_units(units, predict):
    originals = [u for u in units if u.prompt]
    pending = contextualize(originals, predict)
    accepted = len(originals) - len(pending)
    accepted_count = sum(
        e for u in originals if u.output is not None for e, _, _ in u.parts
    )
    retries = [(u, clauses(u)) for u in pending]
    children = [c for _, cs in retries if len(cs) > 1 for c in cs]
    contextualize(children, predict)
    work = [u for u in units if not u.prompt] + [c for _, cs in retries for c in cs]
    fallback = sum(bool(u.prompt) and u.output is None for u in work)
    print(
        f"Context accepted: {accepted}/{len(originals)}; clause retries: {len(children) // 2}; fragment fallback: {fallback}",
        file=sys.stderr,
    )
    total, kept = fragments(work, predict)
    for parent, cs in retries:
        parent.output = "".join(c.output for c in cs)
    return total + accepted_count, kept
