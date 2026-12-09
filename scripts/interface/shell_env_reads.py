"""The environment variables a shell script reads: every upper-case $X or ${X...} in its text, minus the names the
script sets itself before it reads them. A name the script reads before its first local assignment, or whose first
assignment's value refers to it (X=${X:-default}), is still an environment read."""
import re

SHELL_VAR = re.compile(r"\$\{?([A-Z_][A-Z0-9_]*)")

# A command word starts a line or follows one of these; a lookbehind of the negated class also matches at the start.
_CMD = r"(?<![^\s;&|({])"
_NAME = r"[A-Z_][A-Z0-9_]*"
_ASSIGN = re.compile(_CMD + rf"({_NAME})=[^\s;&|)]*")
_FOR = re.compile(_CMD + rf"for[ \t]+({_NAME})[ \t]+in\b")
_WORD_LISTS = re.compile(_CMD + r"(local|readonly|declare|export|read)((?:[ \t]+[^\s;&|<>]+)+)")
_LISTED = re.compile(rf"({_NAME})(?:=|$)")
_CLOSERS = {"'": "'", '"': '"', "`": "`", "${": "}", "$(": ")"}


def _opener(text: str, i: int) -> str | None:
    """The quote, ${ or $( starting at i, else None."""
    if text[i] in "'\"`":
        return text[i]
    pair = text[i:i + 2]
    return pair if pair in ("${", "$(") else None


def _close(text: str, i: int) -> int:
    """The index just past the quoted text or ${...}/$(...) that starts at i, nested ones skipped whole."""
    opener = _opener(text, i)
    closer = _CLOSERS[opener]
    k, depth = i + len(opener), 0
    while k < len(text):
        c = text[k]
        if c == closer and depth == 0:
            return k + 1
        if opener == "'":
            k += 1
        elif c == "\\":
            k += 2
        elif _opener(text, k) and (c == "$" or opener in ("${", "$(")):
            k = _close(text, k)
        else:
            depth += opener == "$(" and c == "("
            depth -= opener == "$(" and c == ")"
            k += 1
    return len(text)


def _masked(text: str) -> str:
    """The text, same length, with comments blanked to spaces and quoted text, ${...} and $(...) to dots, so no
    assignment is found inside them and an assignment's value stays one word."""
    out, i = list(text), 0
    while i < len(text):
        if text[i] == "\\":
            i += 2
        elif text[i] == "#" and (i == 0 or text[i - 1] in " \t\n;&|("):
            end = text.find("\n", i)
            end = len(text) if end < 0 else end
            out[i:end] = " " * (end - i)
            i = end
        elif _opener(text, i):
            end = _close(text, i)
            out[i:end] = "." * (end - i)
            i = end
        else:
            i += 1
    return "".join(out)


def _assignments(masked: str):
    """(name, start, end) for each local assignment; end is past the assigned value, or past the name when the form
    has no value (past `in` for a for loop)."""
    for m in (*_ASSIGN.finditer(masked), *_FOR.finditer(masked)):
        yield m.group(1), m.start(1), m.end()
    for m in _WORD_LISTS.finditer(masked):
        for word in re.finditer(r"\S+", m.group(2)):
            listed = _LISTED.match(word.group())
            # A bare `export X` sets nothing: X still comes from the environment.
            if listed and (m.group(1) != "export" or "=" in word.group()):
                yield listed.group(1), m.start(2) + word.start(), m.start(2) + word.end()


def shell_env_reads(text: str) -> set[str]:
    """The names the script reads from its environment (module docstring)."""
    first_read: dict[str, int] = {}
    for m in SHELL_VAR.finditer(text):
        first_read.setdefault(m.group(1), m.start())
    first_assign_end: dict[str, int] = {}
    for name, _start, end in sorted(_assignments(_masked(text)), key=lambda found: found[1]):
        first_assign_end.setdefault(name, end)
    return {name for name, at in first_read.items() if at < first_assign_end.get(name, len(text) + 1)}
