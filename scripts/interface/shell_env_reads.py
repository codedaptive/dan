"""The environment variables a shell script reads: every upper-case $X or ${X...} in its text that no assignment of
X covers. An assignment covers from the end of its value to the end of the text, or, for `local X`, to the end of its
function. A read before the assignment, or inside its value (X=${X:-default}), is still an environment read. Here-
document bodies assign nothing, and a body under a quoted delimiter (<<'EOF') reads nothing."""
import re

from interface.function_spans import function_spans
from interface.heredoc_bodies import heredoc_bodies

SHELL_VAR = re.compile(r"\$\{?([A-Z_][A-Z0-9_]*)")

# A command word starts a line or follows one of these; a lookbehind of the negated class also matches at the start.
_CMD = r"(?<![^\s;&|({])"
_NAME = r"[A-Z_][A-Z0-9_]*"
# One NAME=value, the value one word or an array's (...).
_ONE_ASSIGN = rf"({_NAME})=(?:\([^)]*\)|[^\s;&|)]*)"
# A simple command made only of assignments: it starts a command (a line, after ; & | ( { or a case arm's `)`, or
# after then/do/else) and ends the command, so a prefix (`X=1 cmd`) and an argument (`make X=1`) are not matched.
_ASSIGNS = re.compile(
    rf"(?m)(?:^|(?<=[;&|(){{])|(?<=\bthen)|(?<=\bdo)|(?<=\belse))[ \t]*"
    rf"((?:{_ONE_ASSIGN}[ \t]+)*{_ONE_ASSIGN})(?=[ \t]*(?:[;&|)]|$))"
)
_ONE = re.compile(_ONE_ASSIGN)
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
    """(name, end, is_local) for each assignment the script makes itself; end is past the assigned value, or past
    the name when the form has no value (past `in` for a for loop). These assign: a simple command made only of
    assignments (`A=1 B=$C`), `for X in`, `read X`, `local X`, and `export`/`readonly`/`declare X=...`. These do
    not: a prefix (`X=1 cmd`, X is set for that command only), an argument (`make X=1`), and a bare `export X`,
    `readonly X` or `declare X`, which leave X as the environment gave it."""
    for run in _ASSIGNS.finditer(masked):
        for m in _ONE.finditer(run.group(1)):
            yield m.group(1), run.start(1) + m.end(), False
    for m in _FOR.finditer(masked):
        yield m.group(1), m.end(), False
    for m in _WORD_LISTS.finditer(masked):
        for word in re.finditer(r"\S+", m.group(2)):
            listed = _LISTED.match(word.group())
            if listed and (m.group(1) in ("local", "read") or "=" in word.group()):
                yield listed.group(1), m.start(2) + word.end(), m.group(1) == "local"


def _blanked(text: str, spans) -> str:
    """The text, same length, with each (start, end, ...) span's characters other than newlines turned to spaces."""
    out = list(text)
    for start, end, *_ in spans:
        out[start:end] = re.sub(r"[^\n]", " ", text[start:end])
    return "".join(out)


def shell_env_reads(text: str) -> set[str]:
    """The names the script reads from its environment (module docstring)."""
    bodies = heredoc_bodies(text)
    # Bodies are blanked before masking: an apostrophe in one ("don't") would otherwise open a quote.
    masked = _masked(_blanked(text, bodies))
    functions = function_spans(masked)
    covers: dict[str, list[tuple[int, int]]] = {}
    for name, end, is_local in _assignments(masked):
        # A local reaches the end of its innermost function: the enclosing span that starts last.
        inside = [span for span in functions if is_local and span[0] <= end < span[1]]
        covers.setdefault(name, []).append((end, max(inside, default=(0, len(text)))[1]))
    reads = SHELL_VAR.finditer(_blanked(text, [body for body in bodies if body[2]]))
    return {m[1] for m in reads if not any(start <= m.start() < stop for start, stop in covers.get(m[1], ()))}
