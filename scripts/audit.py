"""Independent smoke check of saved artifacts. Does not parse arbitrary TeX."""

import argparse
import re
from collections import Counter
from pathlib import Path

PATTERNS = {
    "figures": r"\\begin\{figure\*?\}.*?\\end\{figure\*?\}",
    "graphics": r"\\includegraphics(?:\[[^]]*\])?\{[^}]*\}",
    "references": r"\\(?:[a-zA-Z]*ref|label|cite[a-zA-Z]*|bibitem)\*?(?:\[[^]]*\])*\{[^}]*\}",
    "math": r"\\begin\{(?:equation|align|gather|multline|displaymath)\*?\}.*?\\end\{(?:equation|align|gather|multline|displaymath)\*?\}|\\\[.*?\\\]|\\\(.*?\\\)|(?<!\\)\$\$.*?\$\$|(?<!\\)\$[^$]*?\$",
}


def inventory(root):
    return {p.relative_to(root) for p in root.rglob("*") if p.is_file()}


def audit(source, output):
    counts = Counter()
    names = inventory(source)
    saved = inventory(output)
    pdf = Path("translated.pdf")
    if pdf not in names and pdf in saved:
        saved.remove(pdf)
    if not names or names != saved:
        raise ValueError("different or empty file inventory")
    for name in sorted(names):
        a, b = (root.joinpath(name).read_bytes() for root in (source, output))
        if name.suffix.lower() != ".tex":
            if a != b:
                raise ValueError(f"asset changed: {name}")
            counts["assets"] += 1
            continue
        counts["tex"] += 1
        for kind, pattern in PATTERNS.items():
            matches = re.findall(pattern, a.decode(), re.DOTALL)
            if matches != re.findall(pattern, b.decode(), re.DOTALL):
                raise ValueError(f"{kind} changed: {name}")
            counts[kind] += len(matches)
    return dict(counts)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    print(audit(args.source, args.output))
