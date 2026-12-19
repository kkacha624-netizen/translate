import json
import subprocess
from pathlib import Path

from .latex import split as split


def contract(rows, candidate=None):
    qs = [
        [[edit, [pair[0], pair[1]]], pair[2] if len(pair) == 3 else None]
        for edit, pair in rows
    ]
    return lean([qs, candidate])


def lean(payload, *args):
    result = subprocess.run(
        [
            "lean",
            "-DwarningAsError=true",
            "--run",
            str(Path(__file__).with_name("Contract.lean")),
            *args,
        ],
        input=json.dumps(payload, ensure_ascii=False).encode() + b"\n",
        check=False,
        capture_output=True,
        timeout=120,
    )
    if result.returncode:
        raise RuntimeError(
            (result.stderr or result.stdout).decode(errors="replace")[:500]
        )
    return json.loads(result.stdout)


def render(rows):
    ok, output = contract(rows)
    if not ok:
        raise ValueError("Lean rejected the rendered document")
    return output


def check(rows, output):
    return contract(rows, output)[0]


def main():
    from .cli import run

    run()
