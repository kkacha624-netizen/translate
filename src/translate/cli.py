import argparse
import re
import shutil
import subprocess
import tarfile
import tempfile
from contextlib import contextmanager
from pathlib import Path
from urllib.request import urlopen

from . import split
from .context import Unit, groups, translate_units
from .glossary import Glossary
from .model import high_quality, local_model, ollama
from .pdf import compile_pdf

LIMIT = 128 * 1024 * 1024


def unpack(stream, root):
    total = 0
    with tarfile.open(fileobj=stream, mode="r|*") as archive:
        for index, member in enumerate(archive):
            total += member.size
            if index >= 4096 or total > LIMIT or member.size < 0:
                raise ValueError("archive exceeds limits")
            name = member.name
            if (
                name.startswith("/")
                or ".." in name.split("/")
                or "\\" in name
                or ":" in name
            ):
                raise ValueError("unsafe path")
            if member.isdir():
                continue
            if not member.isfile() or member.issparse() or member.linkname:
                raise ValueError("unsupported archive member")
            file = root / name
            file.parent.mkdir(parents=True, exist_ok=True)
            with file.open("xb") as dst:
                shutil.copyfileobj(archive.extractfile(member), dst)


@contextmanager
def source(args):
    if args.source:
        yield args.source.resolve(strict=True)
        return
    if not re.fullmatch(r"[0-9]{4}\.[0-9]{4,5}(?:v[1-9][0-9]*)?", args.arxiv):
        raise ValueError("invalid arXiv ID")
    with tempfile.TemporaryDirectory() as tmp:
        with urlopen(f"https://arxiv.org/src/{args.arxiv}", timeout=60) as stream:
            unpack(stream, Path(tmp))
        yield Path(tmp)


def translate(root, output, predict, *, glossary=None, pdf=False, main=None):
    glossary = glossary or Glossary()
    root = root.resolve(strict=True)
    output = output.absolute()
    if (
        not root.is_dir()
        or output.exists()
        or output.is_symlink()
        or output.resolve().is_relative_to(root)
    ):
        raise ValueError("use an input folder and a new output path outside it")
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=output.parent) as tmp:
        stage = Path(tmp) / "paper"
        stage.mkdir()
        spans = []
        documents = []
        for path in sorted(root.rglob("*")):
            if path.is_symlink() or path.is_junction():
                raise ValueError("links are unsupported")
            dst = stage / path.relative_to(root)
            if path.is_dir():
                dst.mkdir()
            elif path.is_file() and path.suffix.lower() == ".tex":
                raw = path.read_bytes().decode()
                pieces = list(glossary.expand(split(raw)))
                if "".join(x for _, x, _ in pieces) != raw:
                    raise ValueError(f"scanner lost input in {path.name}")
                pieces = [Unit(group) for group in groups(pieces)]
                documents.append((dst, len(spans), len(pieces)))
                spans.extend(pieces)
            elif path.is_file():
                shutil.copyfile(path, dst)
            else:
                raise ValueError("special files are unsupported")
        if not any(e for u in spans for e, _, _ in u.parts):
            raise ValueError("no English LaTeX prose found")
        count, fallback = translate_units(spans, predict)
        result = [u.output for u in spans]
        if fallback == count:
            raise ValueError("no translations accepted")
        for path, start, size in documents:
            path.write_bytes("".join(result[start : start + size]).encode())
        if pdf:
            compile_pdf(stage, main)
        stage.rename(output)
        return len(documents), count, fallback


def run():
    parser = argparse.ArgumentParser(
        description="Translate a LaTeX project into Japanese"
    )
    inputs = parser.add_mutually_exclusive_group(required=True)
    inputs.add_argument("--arxiv")
    inputs.add_argument("--source", type=Path)
    models = parser.add_mutually_exclusive_group()
    models.add_argument("--model", type=Path, default=Path(".model/m2m"))
    models.add_argument("--ollama")
    models.add_argument(
        "--high-quality",
        action="store_true",
        help="TranslateGemma 12B with M2M100 recovery",
    )
    parser.add_argument("--output", type=Path, default=Path("out-ja"))
    parser.add_argument("--glossary", type=Path)
    parser.add_argument("--pdf", action="store_true")
    parser.add_argument("--main", type=Path)
    args = parser.parse_args()
    try:
        glossary = Glossary(
            args.glossary.read_text(encoding="utf-8-sig") if args.glossary else ""
        )
        with source(args) as root:
            docs, total, kept = translate(
                root,
                args.output,
                high_quality(args.model)
                if args.high_quality
                else lambda texts: (
                    ollama(args.ollama, texts)
                    if args.ollama
                    else local_model(args.model, texts)
                ),
                glossary=glossary,
                pdf=args.pdf,
                main=args.main,
            )
    except (
        ValueError,
        RuntimeError,
        OSError,
        tarfile.TarError,
        KeyError,
        subprocess.TimeoutExpired,
    ) as exc:
        parser.error(str(exc))
    print(
        f"{args.output} | {docs} TeX | {total - kept}/{total} translated | {kept} unchanged | Lean OK"
    )
