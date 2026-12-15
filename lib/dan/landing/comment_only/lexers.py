import io
import re
import tokenize
from collections.abc import Callable
from pathlib import Path

from dan.landing.comment_only.c_family import c_family_code
from dan.landing.comment_only.scan import line_end, squash_spaces

PY_DIRECTIVE = re.compile(r"type:|noqa|pragma|pylint:|mypy:|pyright:|ruff:|fmt:|isort:|yapf:|nosec|pyre-", re.I)
PY_CODING = re.compile(r"^[ \t\f]*#.*?coding[:=]")


def python_code(text: str) -> str:
    """Python's tokens without comments or the line breaks that end no statement. Docstrings are strings and stay;
    so does a comment a tool reads: a #! line, a coding line, type:, noqa, pragma and the linters' own."""
    kept = []
    for tok in tokenize.generate_tokens(io.StringIO(text).readline):
        if tok.type == tokenize.NL:
            continue
        if tok.type == tokenize.COMMENT and not (
            PY_DIRECTIVE.search(tok.string)
            or tok.start == (1, 0)
            and tok.string.startswith("#!")
            or tok.start[0] <= 2
            and PY_CODING.match(tok.line)
        ):
            continue
        kept.append(f"{tokenize.tok_name[tok.type]} {'' if tok.type == tokenize.NEWLINE else tok.string}")
    return "\n".join(kept)


def toml_code(text: str) -> str:
    """TOML with each # comment replaced by a space; strings verbatim."""
    pieces, i, start = [], 0, 0
    while i < len(text):
        c = text[i]
        if c == "#":
            end = line_end(text, i)
            pieces += [(False, text[start:i]), (False, " ")]
            i = start = end
            continue
        if c in "\"'":
            triple = text.startswith(c * 3, i)
            close = c * 3 if triple else c
            j = i + len(close)
            while True:
                if j >= len(text) or (not triple and text[j] == "\n"):
                    raise ValueError("unterminated string")
                if c == '"' and text[j] == "\\":
                    j += 2
                elif text.startswith(close, j):
                    j += len(close)
                    while triple and j < len(text) and text[j] == c:
                        j += 1  # up to two quotes may end the string's own text
                    break
                else:
                    j += 1
            pieces += [(False, text[start:i]), (True, text[i:j])]
            i = start = j
            continue
        i += 1
    pieces.append((False, text[start:]))
    return squash_spaces(pieces)


COMMENT_RULES: dict[str, Callable[[str], str]] = {
    ".py": python_code,
    ".pyi": python_code,
    ".toml": toml_code,
    ".rs": lambda text: c_family_code(text, "rust"),
    ".swift": lambda text: c_family_code(text, "swift"),
}


def code_text(path: str, text: str) -> str | None:
    """The file's text with its comments out, by its language; None when there is no rule for it or the text does not
    read as that language (such a file is never comment-only: it counts as code)."""
    rule = COMMENT_RULES.get(Path(path).suffix)
    if rule is None:
        return None
    try:
        return rule(text)
    except (ValueError, SyntaxError, tokenize.TokenError, IndexError):
        return None
