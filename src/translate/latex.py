"""Conservative scanner. Every character belongs to exactly one span."""

import re

TOKEN = re.compile(r"\\(?:[a-zA-Z@]+\*?|.)|\$\$?|%[^\n]*|[{}~&#_^]|\n[ \t]*\n", re.S)
ENV = re.compile(r"\\begin\s*\{([\w*@.-]+)\}")
PROSE = set(
    "document abstract itemize enumerate description quote quotation center flushleft flushright theorem proof lemma definition corollary remark".split()
)
TEXT = set(
    "section subsection subsubsection chapter paragraph subparagraph title textbf textit textsf textrm emph footnote caption underline".split()
)
MATH = {"$": "$", "$$": "$$", r"\(": r"\)", r"\[": r"\]"}


def group_end(s, start):
    stack = [s[start]]
    for m in re.compile(r"\\.|%[^\n]*|[][{}]", re.S).finditer(s, start + 1):
        t = m[0]
        if t == "{" or (t == "[" and stack[-1] == "["):
            stack.append(t)
        elif (stack[-1], t) in (("{", "}"), ("[", "]")):
            stack.pop()
            if not stack:
                return m.end()
    raise ValueError(f"unclosed argument at {start}")


def command_end(s, m):
    name = m[0][1:].rstrip("*")
    i = m.end()
    if name == "verb" and i < len(s):
        return s.index(s[i], i + 1) + 1
    if not name.isalpha():
        return i
    while arg := re.compile(r"\s*([\[{])").match(s, i):
        if arg[1] == "{" and name in TEXT:
            return arg.end()
        i = group_end(s, arg.start(1))
    return i


def close(s, start, marker):
    pattern = re.compile(re.escape(marker) + r"|\\.|%[^\n]*", re.S)
    for match in pattern.finditer(s, start):
        if match[0] == marker:
            return match.end()
    raise ValueError(f"missing {marker} after {start}")


def split(s):
    parts = []

    def fixed(x):
        if x:
            parts.append((False, x))

    def prose(x):
        body = x.strip()
        if not body:
            fixed(x)
            return
        fixed(x[: len(x) - len(x.lstrip())])
        parts.append((bool(re.search("[A-Za-z]{2}", body)), body))
        fixed(x[len(x.rstrip()) :])

    i = 0
    doc = re.search(r"(?m)^[ \t]*\\begin\s*\{document\}", s)
    if doc:
        title = re.search(r"(?m)^[ \t]*\\title\s*\{", s[: doc.start()])
        if title:
            end = group_end(s, title.end() - 1)
            fixed(s[: title.end()])
            parts.extend(split(s[title.end() : end - 1]))
            i = end - 1
        fixed(s[i : doc.end()])
        i = doc.end()
    while m := TOKEN.search(s, i):
        prose(s[i : m.start()])
        t = m[0]
        i = m.end()
        if t in MATH:
            i = close(s, i, MATH[t])
        elif t == r"\begin" and (env := ENV.match(s, m.start())):
            i = env.end()
            if env[1] not in PROSE:
                marker = r"\end{" + env[1] + "}"
                if env[1] in ("verbatim", "lstlisting", "minted"):
                    i = s.index(marker, i) + len(marker)
                else:
                    i = close(s, i, marker)
        elif t.startswith("\\"):
            i = command_end(s, m)
            if s[m.start() : i] == r"\end{document}":
                i = len(s)
        fixed(s[m.start() : i])
    prose(s[i:])
    return parts
