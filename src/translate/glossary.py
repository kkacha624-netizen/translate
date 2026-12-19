import re

JAPANESE = re.compile("[ぁ-ヿ一-鿿]")


class Glossary:
    def __init__(self, data=""):
        self.terms = {}
        for number, line in enumerate(data.splitlines(), 1):
            if not line.strip() or line.startswith("#"):
                continue
            fields = line.split("\t")
            if len(fields) != 2:
                raise ValueError(f"expected TSV on line {number}")
            key, term = (field.strip() for field in fields)
            key = " ".join(key.lower().split())
            if (
                not key
                or not key.isascii()
                or key in self.terms
                or not JAPANESE.search(term)
                or any(ord(c) < 32 or c in "\\{}$&#%_^~" for c in term)
            ):
                raise ValueError(
                    f"invalid or duplicate glossary entry on line {number}"
                )
            self.terms[key] = term
        keys = sorted(self.terms, key=len, reverse=True)
        alternatives = "|".join(re.escape(k).replace(r"\ ", r"\s+") for k in keys)
        self.pattern = (
            re.compile(r"(?<!\w)(?:" + alternatives + r")(?!\w)", re.I | re.ASCII)
            if keys
            else None
        )

    def expand(self, parts):
        for edit, text in parts:
            if not edit or not self.pattern:
                yield edit, text, None
                continue
            start = 0
            for match in self.pattern.finditer(text):
                yield from self.fragment(text[start : match.start()])
                yield True, match[0], self.terms[" ".join(match[0].lower().split())]
                start = match.end()
            yield from self.fragment(text[start:])

    @staticmethod
    def fragment(text):
        for match in re.finditer(r"^\s+|\S(?:.*\S)?|\s+$", text, re.DOTALL):
            yield bool(re.search("[a-zA-Z]{2}", match[0])), match[0], None
