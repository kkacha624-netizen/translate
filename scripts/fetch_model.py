"""Download only model data and verify it against the tested release."""

from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.request import urlopen

BASE = "https://huggingface.co/jncraton/m2m100_418M-ct2-int8/resolve/main/"
FILES = {
    "config.json": "4244772990E30069563E3DDFB4AD6DC95BDFD2AC3DE667EA8858C9B0A8433FA8",
    "model.bin": "D6703DD9F920FF896E45C3D97B490761BED5944937B90BBE6A7245F5652542D4",
    "sentencepiece.bpe.model": "D8F7C76ED2A5E0822BE39F0A4F95A55EB19C78F4593CE609E2EDBC2AEA4D380A",
    "shared_vocabulary.json": "7EB5D0FF184C6095C7C10F9911C0AEA492250ABD12854F9C3D787C64B1C6397E",
}
root = Path(".model/m2m")
root.mkdir(parents=True, exist_ok=True)
for name, expected in FILES.items():
    target = root / name
    with TemporaryDirectory(dir=root) as tmp:
        file = Path(tmp) / name
        digest = sha256()
        with (
            (
                target.open("rb")
                if target.exists()
                else urlopen(BASE + name, timeout=120)
            ) as src,
            file.open("wb") as dst,
        ):
            while chunk := src.read(1024 * 1024):
                digest.update(chunk)
                dst.write(chunk)
        if digest.hexdigest().upper() != expected:
            raise SystemExit(f"unexpected model data: {name}")
        if not target.exists():
            file.rename(target)
        print("OK", name)
