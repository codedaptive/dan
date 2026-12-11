"""The here-document bodies of a shell script."""
import re

# `<<` or `<<-` and its delimiter word, bare, quoted or backslash-quoted (`<<\EOF`); the lookbehind and the word's first
# letter keep out `<<<`.
_HEREDOC = re.compile(r"(?<!<)<<(-?)[ \t]*(\\?)(['\"]?)([A-Za-z_][A-Za-z0-9_]*)\3")


def heredoc_bodies(text: str) -> list[tuple[int, int, bool]]:
    """(start, end, quoted) for each here-document body: the lines after its `<<` line up to, not including, its
    delimiter line. quoted is True when the delimiter was quoted or backslash-quoted, so the shell expands nothing in
    the body. A `<<` with no delimiter line after it has no body; one in a comment or a string is not told apart, so
    it takes a body when a delimiter line follows. A second `<<` on the same line takes the body after the first
    one's delimiter line, as the shell does."""
    bodies: list[tuple[int, int, bool]] = []
    resume = 0
    for m in _HEREDOC.finditer(text):
        if bodies and bodies[-1][0] <= m.start() < resume:
            continue
        start = max(text.find("\n", m.end()) + 1 or len(text), resume)
        tabs = "\t*" if m.group(1) else ""
        close = re.compile(rf"^{tabs}{m.group(4)}$", re.M).search(text, start)
        if close:
            bodies.append((start, close.start(), bool(m.group(2) or m.group(3))))
            resume = close.end() + 1
    return bodies
