import os
import re
import shutil
import subprocess
import tempfile
from pathlib import Path

from . import lean
from .glossary import JAPANESE


def approve(pdf, refs, glyphs, japanese):
    flags = [pdf, refs, glyphs, japanese]
    if not lean([pdf, [refs, [glyphs, japanese]]], "pdf"):
        errors = [
            name
            for name, ok in zip(
                ("PDF", "references", "glyphs", "Japanese text"), flags, strict=True
            )
            if not ok
        ]
        raise ValueError("PDF rejected: " + ", ".join(errors))


def isolated(work, *args):
    cmd = [
        "bwrap",
        "--unshare-all",
        "--die-with-parent",
        "--new-session",
        "--clearenv",
        "--setenv",
        "PATH",
        "/usr/bin",
        "--setenv",
        "HOME",
        "/work",
        "--setenv",
        "LANG",
        "C.UTF-8",
        "--setenv",
        "openin_any",
        "a",
        "--setenv",
        "openout_any",
        "p",
        "--dev",
        "/dev",
        "--proc",
        "/proc",
        "--tmpfs",
        "/tmp",
    ]
    cache = Path.home() / ".cache/translate-lua/usr/share/texlive/texmf-dist"
    tree = os.getenv("LATEXTRANSLATE_TEXMF") or (cache if cache.is_dir() else None)
    if tree:
        cmd.extend(
            [
                "--ro-bind",
                str(Path(tree).resolve(strict=True)),
                "/extra",
                "--setenv",
                "TEXMFHOME",
                "/extra",
            ]
        )
    for path in (
        "/usr",
        "/etc/texmf",
        "/etc/fonts",
        "/var/lib/texmf",
        "/var/cache/fontconfig",
    ):
        if Path(path).exists():
            cmd.extend(["--ro-bind", path, path])
    cmd.extend(
        [
            "--tmpfs",
            "/usr/local",
            "--symlink",
            "usr/lib",
            "/lib",
            "--symlink",
            "usr/lib64",
            "/lib64",
            "--symlink",
            "usr/bin",
            "/bin",
            "--bind",
            str(work),
            "/work",
            "--chdir",
            "/work",
        ]
    )
    result = subprocess.run(
        [*cmd, *args],
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        timeout=180,
        check=False,
    )
    if result.returncode:
        raise ValueError(result.stdout[-1400:].decode(errors="replace"))
    return result.stdout.decode(errors="replace")


def compile_pdf(stage, main=None):
    if main is None:
        roots = [
            p
            for p in stage.rglob("*.tex")
            if re.search(r"(?m)^\s*\\documentclass", p.read_text())
        ]
        if len(roots) != 1:
            raise ValueError("specify --main with one relative .tex path")
        main = roots[0].relative_to(stage)
    if (
        main.is_absolute()
        or ".." in main.parts
        or not re.fullmatch(r"[\w./-]+\.tex", main.as_posix())
    ):
        raise ValueError("invalid --main")
    target = stage / "translated.pdf"
    if target.exists():
        raise ValueError("translated.pdf already exists")
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp) / "build"
        shutil.copytree(stage, work)
        path = work / main
        tex = path.read_text()
        if not re.search(r"(?m)^\s*\\usepackage(?:\[[^]]*\])?\{[^}]*luatexja", tex):
            tex, n = re.subn(
                r"(?m)^([ \t]*\\begin\s*\{document\})",
                lambda m: r"\usepackage{luatexja}" + "\n" + m[1],
                tex,
                count=1,
            )
            if not n:
                raise ValueError("missing document environment")
        path.write_text(tex)
        base = path.parent
        job = "translation-build"

        def artifact(ext):
            f = base / (job + ext)
            if not f.is_file() or f.is_symlink():
                raise ValueError("missing build output " + ext)
            return f

        if any(base.glob(job + ".*")):
            raise ValueError("build filename collision")
        bbl = path.with_suffix(".bbl")
        if bbl.is_file():
            shutil.copyfile(bbl, base / (job + ".bbl"))
        for iteration in range(4):
            isolated(
                base,
                "lualatex",
                "-no-shell-escape",
                "-halt-on-error",
                "-interaction=nonstopmode",
                "-jobname=" + job,
                "./" + path.name,
            )
            log = artifact(".log").read_text(errors="replace")
            refs = not re.search(
                r"undefined (?:references|citations)|(?:Reference|Citation).*undefined|Rerun to get|multiply defined",
                log,
                re.I,
            )
            if iteration and refs:
                break
        pdf = artifact(".pdf")
        text = isolated(base, "pdftotext", pdf.name, "-")
        data = pdf.read_bytes()
        approve(
            data.startswith(b"%PDF-"),
            refs,
            "Missing character:" not in log,
            bool(JAPANESE.search(text)),
        )
        target.write_bytes(data)
