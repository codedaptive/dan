"""The case names a bash runner's `check NAME BODY` lines give, read from its text without running it."""
import itertools
from pathlib import Path
import re
import sys
from typing import NamedTuple

sys.path.insert(0, str(Path(__file__).resolve().parent))
from shell_words import shell_words  # noqa: E402

# One word as shell_words.py yields it: its parts, each a tuple whose first item names the kind.
_Word = tuple[tuple[str, ...], ...]
_HEADER = re.compile(r"\s*(\w+)\(\)\s*\{")
# A literal word a function echoes: `echo allowed ;;` gives allowed; `echo "$1"` gives nothing.
_ECHO = re.compile(r"\becho[ \t]+([^\s;&|)\"'$\\`]+)(?=[\s;&|)]|$)")


class _Text(NamedTuple):
    lines: list[str]
    functions: dict[str, tuple[int, int]]  # name -> first and last line of its definition


def check_names(text: str) -> list[str | None]:
    """Every name each `check` line (its first word, after indentation, outside a comment) can give, in line order.

    A literal name is itself. A name that is exactly one `$(cmd "a" "b")` gives each literal argument. Inside a
    function, `$N` and `${N##*/}` give one name per line-start call of that function, with that call's Nth word
    (`##*/` keeps what follows its last `/`), and a `$VAR` the function assigns as `VAR=$(FUNC ...)` gives one name
    per literal word FUNC echoes. Anything else stays as written. A first argument that cannot be parsed is None."""
    lines = text.splitlines()
    runner = _Text(lines, _functions(lines))
    names: list[str | None] = []
    for n, line in enumerate(runner.lines):
        rest = _command(line, "check")
        if rest is None:
            continue
        try:
            names += dict.fromkeys(_expand(next(shell_words(rest), ()), _enclosing(runner, n), runner))
        except ValueError:
            names.append(None)
    return names


def _functions(lines: list[str]) -> dict[str, tuple[int, int]]:
    """Each `name() {` definition's line span: its own line when it closes there, else up to the next line `}`."""
    found = {}
    for n, line in enumerate(lines):
        header = _HEADER.match(line)
        if header is None:
            continue
        end = n
        if not line.rstrip().endswith("}"):
            end = next((k for k in range(n + 1, len(lines)) if lines[k].rstrip() == "}"), len(lines) - 1)
        found[header[1]] = (n, end)
    return found


def _enclosing(runner: _Text, n: int) -> str | None:
    inside = [(start, name) for name, (start, end) in runner.functions.items() if start < n <= end]
    return max(inside)[1] if inside else None


def _command(line: str, name: str) -> str | None:
    """What follows `name` when it is the line's first word, else None."""
    head = re.match(rf"\s*{re.escape(name)}(?=[ \t]|$)", line)
    return line[head.end():] if head else None


def _expand(word: _Word, function: str | None, runner: _Text) -> list[str | None]:
    if len(word) == 1 and word[0][0] == "cmd":
        return [_render(arg) for arg in list(shell_words(word[0][1]))[1:] if _is_literal(arg)] or [word[0][2]]
    if function is None or not any(_positional(part) for part in word):
        return _products(word, None, function, runner)
    names: list[str | None] = []
    for args in _calls(function, runner) or [None]:
        names += _products(word, args, function, runner)
    return names


def _calls(function: str, runner: _Text) -> list[list[str]]:
    """The words, as written, of each line-start call of `function`."""
    calls = []
    for line in runner.lines:
        rest = _command(line, function)
        if rest is not None:
            calls.append([_render(arg) for arg in shell_words(rest)])
    return calls


def _products(word: _Word, args: list[str] | None, function: str | None, runner: _Text) -> list[str | None]:
    choices = [_choices(part, args, function, runner) for part in word]
    return ["".join(name) for name in itertools.product(*choices)]


def _choices(part: tuple[str, ...], args: list[str] | None, function: str | None, runner: _Text) -> list[str]:
    if part[0] == "lit":
        return [part[1]]
    if part[0] == "cmd" or part[2] not in ("", "##*/"):
        return [part[-1]]
    if _positional(part):
        if args is None:
            return [part[3]]
        value = args[int(part[1]) - 1] if int(part[1]) <= len(args) else ""
        return [value.rsplit("/", 1)[-1] if part[2] else value]
    if part[2]:
        return [part[3]]
    return _echoed(part[1], function, runner) or [part[3]]


def _echoed(var: str, function: str | None, runner: _Text) -> list[str]:
    """The literal words echoed by the FUNC in `function`'s `var=$(FUNC ...)`; none when there is no such line."""
    if function is None:
        return []
    start, end = runner.functions[function]
    body = "\n".join(runner.lines[start:end + 1])
    called = re.search(rf"(?<![\w$]){re.escape(var)}=\$\(\s*(\w+)", body)
    if called is None or called[1] not in runner.functions:
        return []
    start, end = runner.functions[called[1]]
    return list(dict.fromkeys(_ECHO.findall("\n".join(runner.lines[start:end + 1]))))


def _positional(part: tuple[str, ...]) -> bool:
    return part[0] == "param" and part[1].isdigit() and part[1] != "0"


def _is_literal(word: _Word) -> bool:
    return all(part[0] == "lit" for part in word)


def _render(word: _Word) -> str:
    """The word with its quotes and escapes removed and each expansion as written."""
    return "".join(part[1] if part[0] == "lit" else part[-1] for part in word)
