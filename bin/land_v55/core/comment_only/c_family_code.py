# c_family_code: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

C_DIRECTIVE = re.compile(r"swiftlint:|swift-format-ignore|sourcery:|periphery:|rustfmt:|clippy:")
DOC_CODE = {"rust": re.compile(r"```|~~~|@Snippet|^[ \t]*(?:///|//!|\*)[ \t]*(?: {4}|\t)\S", re.M),
            "swift": re.compile(r"@Snippet")}
RUST_CHAR = re.compile(r"'(?:[^'\\\n]|\\(?:x[0-9a-fA-F]{2}|u\{[0-9a-fA-F_]{1,6}\}|.))'")
RUST_RAW = re.compile(r'r(#*)"')
SWIFT_OPEN = re.compile(r'(#*)("""|"|/)')
LINE_DOC = {"rust": ("///", "//!"), "swift": ("///",)}


def _block_end(text: str, i: int) -> int:
    """The end of the nested /* */ comment that starts at i (Rust and Swift both nest them)."""
    depth, j = 0, i
    while j < len(text):
        if text.startswith("/*", j):
            depth, j = depth + 1, j + 2
        elif text.startswith("*/", j):
            depth, j = depth - 1, j + 2
            if not depth:
                return j
        else:
            j += 1
    raise ValueError("unterminated block comment")


def _line_doc(text: str, i: int, lang: str) -> str | None:
    """The doc marker of the // comment at i: Rust's /// (not ////) and //!, Swift's /// (any longer run too)."""
    for mark in LINE_DOC[lang]:
        if text.startswith(mark, i) and not (lang == "rust" and mark == "///" and text.startswith("////", i)):
            return mark
    return None


def _block_doc(text: str, i: int) -> bool:
    return (text.startswith("/**", i) and not text.startswith(("/***", "/**/"), i)) or text.startswith("/*!", i)


def _rust_string(text: str, i: int) -> int | None:
    """The end of a string or char literal that starts at i, or None when none starts there."""
    c = text[i]
    if c == '"':
        j = i + 1
        while j < len(text):
            if text[j] == "\\":
                j += 2
            elif text[j] == '"':
                return j + 1
            else:
                j += 1
        raise ValueError("unterminated string")
    if c == "'":
        m = RUST_CHAR.match(text, i)
        return m.end() if m else None                 # no match: a lifetime's quote, which is code
    if c == "r" and (m := RUST_RAW.match(text, i)):
        before = text[i - 1] if i else ""
        prefix_ok = not (before.isalnum() or before == "_") or (
            before in "bc" and not (i > 1 and (text[i - 2].isalnum() or text[i - 2] == "_")))
        if prefix_ok:
            close = '"' + m.group(1)
            end = text.find(close, m.end())
            if end < 0:
                raise ValueError("unterminated raw string")
            return end + len(close)
    return None


def _swift_string(text: str, i: int) -> int | None:
    """The end of the string or #/regex/# literal that starts at i, interpolations included, or None."""
    m = SWIFT_OPEN.match(text, i)
    if not m or (m.group(2) == "/" and not m.group(1)):
        return None                                   # a bare /: division or a bare regex, read as code
    hashes, quote = m.group(1), m.group(2)
    close = (quote if quote != "/" else "/") + hashes
    escape = "\\" + hashes
    j = m.end()
    while j < len(text):
        if quote != "/" and text.startswith(escape, j):
            k = j + len(escape)
            j = _swift_interpolation(text, k + 1) if text[k:k + 1] == "(" else k + 1
        elif text.startswith(close, j):
            return j + len(close)
        elif text[j] == "\n" and quote == '"':
            raise ValueError("unterminated string")
        else:
            j += 1
    raise ValueError("unterminated string")


def _swift_interpolation(text: str, j: int) -> int:
    depth = 1
    while j < len(text):
        if (end := _swift_string(text, j)) is not None:
            j = end
            continue
        if text[j] == "(":
            depth += 1
        elif text[j] == ")":
            depth -= 1
            if not depth:
                return j + 1
        j += 1
    raise ValueError("unterminated interpolation")


def c_family_code(text: str, lang: str) -> str:
    """Rust or Swift source with each comment replaced by a space, except a doc comment (or a run of doc lines of one
    kind, blank lines between) that a tool reads, and a comment a linter or formatter reads: those stay as code. A
    Rust doc comment holding a code block is read (a doc test), so any change in it is code; a Swift one only with a
    compiled snippet (@Snippet, DOC_CODE)."""
    pieces, i, start = [], 0, 0
    literal = _rust_string if lang == "rust" else _swift_string
    while i < len(text):
        if text.startswith("//", i):
            mark, end = _line_doc(text, i, lang), _line_end(text, i)
            while mark:                                    # a doc group: the same marker after only whitespace
                k = end
                while k < len(text) and text[k].isspace():
                    k += 1
                if k >= len(text) or _line_doc(text, k, lang) != mark:
                    break
                end = _line_end(text, k)
        elif text.startswith("/*", i):
            mark, end = _block_doc(text, i), _block_end(text, i)
        else:
            end = literal(text, i)
            if end is None:
                i += 1
                continue
            pieces += [(False, text[start:i]), (True, text[i:end])]
            i = start = end
            continue
        keep = bool(mark) and bool(DOC_CODE[lang].search(text[i:end])) or bool(C_DIRECTIVE.search(text[i:end]))
        pieces += [(False, text[start:i]), (True, text[i:end]) if keep else (False, " ")]
        i = start = end
    pieces.append((False, text[start:]))
    return _squash(pieces)
