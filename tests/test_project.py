import io
import tarfile
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from translate import check, split
from translate.cli import translate, unpack


class Project(unittest.TestCase):
    def test_roundtrip(self):
        with TemporaryDirectory() as tmp:
            source = Path(tmp) / "source"
            dest = Path(tmp) / "ja"
            source.mkdir()
            data = b"\\input{other}\r\nSee $x$ \\ref{a} % note\r\n"
            (source / "main.tex").write_bytes(data)
            (source / "other.tex").write_text(r"Test \label{a}")
            (source / "fig.png").write_bytes(b"\x89PNG")
            self.assertEqual(
                translate(source, dest, lambda texts: ["参照"] * len(texts)), (2, 2, 0)
            )
            self.assertEqual((source / "main.tex").read_bytes(), data)
            self.assertEqual((dest / "fig.png").read_bytes(), b"\x89PNG")
            out = (dest / "main.tex").read_bytes()
            self.assertEqual(out, data.replace(b"See", "参照".encode()))
            parts = split(data.decode())
            rows = [(edit, [s, "参照"]) for edit, s in parts]
            self.assertTrue(check(rows, [s for _, s in split(out.decode())]))
            with self.assertRaises(ValueError):
                translate(source, dest, lambda texts: [])

    def test_no_partial_output(self):
        with TemporaryDirectory() as tmp:
            dest = Path(tmp) / "out"
            with self.assertRaises(ValueError):
                translate(
                    Path("examples/paper"), dest, lambda texts: ["%"] * len(texts)
                )
            self.assertFalse(dest.exists())

    def test_archive(self):
        for name, kind in [
            ("../escape", tarfile.REGTYPE),
            ("/abs", tarfile.REGTYPE),
            ("link", tarfile.SYMTYPE),
            ("ok.tex", tarfile.REGTYPE),
        ]:
            with self.subTest(name=name), TemporaryDirectory() as tmp:
                buf = io.BytesIO()
                with tarfile.open(fileobj=buf, mode="w:gz") as t:
                    info = tarfile.TarInfo(name)
                    info.type = kind
                    t.addfile(info)
                buf.seek(0)
                if name == "ok.tex":
                    unpack(buf, Path(tmp))
                    self.assertTrue((Path(tmp) / name).is_file())
                else:
                    with self.assertRaises(ValueError):
                        unpack(buf, Path(tmp))
