"""Fetch only the pinned ParaNatCom benchmark and local scoring assets."""

import hashlib
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.request import urlopen


def fetch(record):
    root = Path(".model").resolve()
    dst = (root / record["path"]).resolve()
    if not dst.is_relative_to(root) or not record["url"].startswith(
        ("https://huggingface.co/", "https://www2.nict.go.jp/")
    ):
        raise ValueError("invalid benchmark manifest")
    dst.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=dst.parent) as tmp:
        digest = hashlib.sha256()
        path = Path(tmp) / "asset"
        if dst.exists():
            with dst.open("rb") as f:
                digest = hashlib.file_digest(f, "sha256")
        else:
            with urlopen(record["url"], timeout=300) as src, path.open("xb") as out:
                while chunk := src.read(1024**2):
                    digest.update(chunk)
                    out.write(chunk)
        if digest.hexdigest() != record["sha256"]:
            raise ValueError(f"unexpected contents of {dst}")
        if not dst.exists():
            path.rename(dst)
    print("OK", dst.name)


if __name__ == "__main__":
    for row in json.loads(
        Path("evaluation/public-files.json").read_text(encoding="utf8")
    ):
        fetch(row)
