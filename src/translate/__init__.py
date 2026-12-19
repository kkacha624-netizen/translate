import json
import subprocess
from pathlib import Path

from .latex import split as split


def contract(rows, candidate=None):
    result = subprocess.run(
        [
            "lean",
            "-DwarningAsError=true",
            "--run",
            str(Path(__file__).with_name("Contract.lean")),
        ],
        input=json.dumps([rows, candidate], ensure_ascii=False).encode() + b"\n",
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
