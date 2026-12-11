"""Split one bash command into its words, keeping each `$` expansion as a part a caller can resolve."""
from collections.abc import Iterator
import re

# A word is a tuple of parts: ("lit", text), ("param", name, op, raw) for $NAME, $N and ${NAME<op>}, or
# ("cmd", inner, raw) for $(inner). raw is the expansion as written.
_Word = tuple[tuple[str, ...], ...]

_WORD_END = " \t;&|\n"
_DOUBLE_QUOTE_ESCAPES = '$`"\\\n'
_NAME = re.compile(r"[A-Za-z_]\w*")
_BRACED = re.compile(r"(\w+)(.*)", re.S)


def shell_words(text: str) -> Iterator[_Word]:
    """Yield the words of the command at the start of `text`, up to an unquoted `;`, `&`, `|`, a `#` comment or the
    end. A word whose quote or `$(` never closes raises ValueError when it is reached, so a caller that stops early
    never sees an error in the words after it."""
    i = 0
    while True:
        while i < len(text) and text[i] in " \t":
            i += 1
        if i == len(text) or text[i] in "#;&|\n":
            return
        word, i = _word(text, i)
        yield word


def _word(text: str, i: int) -> tuple[_Word, int]:
    parts: list[tuple[str, ...]] = []
    while i < len(text) and text[i] not in _WORD_END:
        c = text[i]
        if c == "'":
            end = text.find("'", i + 1)
            if end < 0:
                raise ValueError("unterminated single quote")
            _add(parts, ("lit", text[i + 1:end]))
            i = end + 1
        elif c == '"':
            i = _double(text, i + 1, parts)
        elif c == "\\":
            _add(parts, ("lit", text[i + 1:i + 2]))
            i += 2
        elif c == "$":
            part, i = _dollar(text, i)
            _add(parts, part)
        else:
            _add(parts, ("lit", c))
            i += 1
    return tuple(parts), i


def _double(text: str, i: int, parts: list[tuple[str, ...]]) -> int:
    """Read a double-quoted span starting after its opening quote into `parts`; return the index after the close."""
    while i < len(text):
        c = text[i]
        if c == '"':
            return i + 1
        if c == "\\" and text[i + 1:i + 2] and text[i + 1] in _DOUBLE_QUOTE_ESCAPES:
            _add(parts, ("lit", text[i + 1]))
            i += 2
        elif c == "$":
            part, i = _dollar(text, i)
            _add(parts, part)
        else:
            _add(parts, ("lit", c))
            i += 1
    raise ValueError("unterminated double quote")


def _dollar(text: str, i: int) -> tuple[tuple[str, ...], int]:
    nxt = text[i + 1:i + 2]
    if nxt == "(":
        end = _command_end(text, i + 2)
        return ("cmd", text[i + 2:end - 1], text[i:end]), end
    if nxt == "{":
        close = text.find("}", i + 2)
        if close < 0:
            raise ValueError("unterminated ${")
        braced = _BRACED.fullmatch(text, i + 2, close)
        if braced is None:
            return ("lit", text[i:close + 1]), close + 1
        return ("param", braced[1], braced[2], text[i:close + 1]), close + 1
    if nxt.isdigit():
        return ("param", nxt, "", text[i:i + 2]), i + 2
    name = _NAME.match(text, i + 1)
    if name is not None:
        return ("param", name[0], "", text[i:name.end()]), name.end()
    return ("lit", "$"), i + 1


def _command_end(text: str, i: int) -> int:
    """The index after the `)` that closes a `$(` whose inside starts at `i`."""
    depth = 1
    while i < len(text):
        c = text[i]
        if c == "'":
            end = text.find("'", i + 1)
            if end < 0:
                raise ValueError("unterminated single quote")
            i = end + 1
            continue
        if c == '"':
            i = _double(text, i + 1, [])
            continue
        if c == "\\":
            i += 2
            continue
        depth += {"(": 1, ")": -1}.get(c, 0)
        i += 1
        if depth == 0:
            return i
    raise ValueError("unterminated $(")


def _add(parts: list[tuple[str, ...]], part: tuple[str, ...]) -> None:
    """Append `part`, joining it to a literal just before it so a plain word is one ("lit", text) part."""
    if part[0] == "lit" and parts and parts[-1][0] == "lit":
        parts[-1] = ("lit", parts[-1][1] + part[1])
    else:
        parts.append(part)
