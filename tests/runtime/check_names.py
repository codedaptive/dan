"""The case names a bash runner's `check NAME BODY` and `step NAME BODY` lines give, read from its text without
running it.

Over 150 lines: resolving a name's `$VAR` from the function that sets it (_literal_echoes and its helpers) is part of
reading the name, and nothing else uses it, so the whole reader stays in one file."""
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
# A quoted string or `$` expansion: never a command's name, and never a literal echo. Each becomes "$".
_EXPANSION = re.compile(r"""'[^']*'|"(?:\\.|[^"\\])*"|\$\((?:[^()]|\([^()]*\))*\)|\$\{[^}]*\}|\$\w+|\$.""")
# A redirection, a separator, or a word, once _EXPANSION has run.
_TOKEN = re.compile(r"\d*>&\d+|\d*>>?\s*[^\s;&|()]+|;;|&&|\|\||[;&|()\n]|[^\s;&|()]+")
# Words that start a command and are not one: what follows them is the command.
_PREFIX = {"{", "!", "if", "then", "elif", "else", "while", "until", "do"}
# Shell keywords and builtins that print nothing.
_SILENT = {"}", "fi", "done", "esac", "for", "unset", "export", "local", "readonly", "shift", "return", ":", "true",
           "false", "[", "[[", "test"}


class _Text(NamedTuple):
    lines: list[str]
    functions: dict[str, tuple[int, int]]  # name -> first and last line of its definition


def check_names(text: str) -> list[str | None]:
    """Every name each `check` or `step` line (its first word, after indentation, outside a comment) can give, in
    line order. `step() {`, the definition, is not such a line. A line inside a function gives its names once per
    line-start call of that function, so a name two calls both give is listed twice; within one call, or outside a
    function, each name is listed once.

    A literal name is itself. A name that is exactly one `$(cmd "a" "b")` gives each literal argument, and an
    unresolved argument, or no literal argument at all, adds one unknown name, None. Inside a function, `$N` and
    `${N##*/}` give one name per line-start call of that function, with that call's Nth word (`##*/` keeps what
    follows its last `/`), and a `$VAR` the function assigns as `VAR=$(FUNC ...)` gives one name per word FUNC
    echoes, when all FUNC prints is literal echoes (see _literal_echoes). A name whose text still
    depends on an expansion none of these resolves to literal text is None, as is a first argument that cannot be
    parsed: the name is unknown, so it may be any case."""
    lines = text.splitlines()
    runner = _Text(lines, _functions(lines))
    names: list[str | None] = []
    for n, line in enumerate(runner.lines):
        rest = _command(line, "(?:check|step)")
        if rest is None:
            continue
        try:
            names += _expand(next(shell_words(rest), ()), _enclosing(runner, n), runner)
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
    """What follows the word the regex `name` matches when it is the line's first word, else None."""
    head = re.match(rf"\s*{name}(?=[ \t]|$)", line)
    return line[head.end():] if head else None


def _expand(word: _Word, function: str | None, runner: _Text) -> list[str | None]:
    """The names `word` gives for each line-start call of `function`, each call's repeats folded; one pass with no
    call's words outside a function or in one never called at a line start. A call's words are parsed only when
    `word` reads one (`$N`), so a call line that cannot be parsed leaves a name that does not read it known."""
    positional = any(_positional(part) for part in word)
    names: list[str | None] = []
    for rest in (_calls(function, runner) if function else []) or [None]:
        args = list(shell_words(rest)) if positional and rest is not None else None
        names += dict.fromkeys(_row(word, args, function, runner))
    return names


def _row(word: _Word, args: list[_Word] | None, function: str | None, runner: _Text) -> list[str | None]:
    """The names `word` gives for one call's words `args`."""
    if len(word) == 1 and word[0][0] == "cmd":
        cmd_args = list(shell_words(word[0][1]))[1:]
        literal = [_render(arg) for arg in cmd_args if _is_literal(arg)]
        return literal + [None] if len(literal) < len(cmd_args) or not literal else literal
    return _products(word, args, function, runner)


def _calls(function: str, runner: _Text) -> list[str]:
    """What follows `function` on each line-start call of it."""
    return [rest for rest in (_command(line, function) for line in runner.lines) if rest is not None]


def _products(word: _Word, args: list[_Word] | None, function: str | None, runner: _Text) -> list[str | None]:
    """Each name the parts' choices combine to; None, unknown, for a combination with an unresolved part."""
    choices = [_choices(part, args, function, runner) for part in word]
    return [None if None in name else "".join(name) for name in itertools.product(*choices)]


def _choices(part: tuple[str, ...], args: list[_Word] | None, function: str | None,
             runner: _Text) -> list[str | None]:
    """The texts one part can be; [None] when it is an expansion left unresolved."""
    if part[0] == "lit":
        return [part[1]]
    if part[0] == "cmd" or part[2] not in ("", "##*/"):
        return [None]
    if not _positional(part):
        return [None] if part[2] else _echoed(part[1], function, runner) or [None]
    if args is None:
        return [None]
    return [_render(args[int(part[1]) - 1] if int(part[1]) <= len(args) else (), bool(part[2]))]


def _echoed(var: str, function: str | None, runner: _Text) -> list[str]:
    """The words the FUNC in `function`'s `var=$(FUNC ...)` echoes; none when there is no such line or FUNC prints
    more than literal echoes."""
    if function is None:
        return []
    start, end = runner.functions[function]
    body = "\n".join(runner.lines[start:end + 1])
    called = re.search(rf"(?<![\w$]){re.escape(var)}=\$\(\s*(\w+)", body)
    if called is None or called[1] not in runner.functions:
        return []
    start, end = runner.functions[called[1]]
    return list(dict.fromkeys(_literal_echoes(runner.lines[start:end + 1]) or []))


def _literal_echoes(definition: list[str]) -> list[str] | None:
    """What a function prints, one item per `echo` with no quote or `$` in its arguments, when nothing else of it can
    print: every other command is a keyword or builtin in _SILENT, is piped on, or redirects its output with `>`.
    None when anything else can print (`python3 x.py || echo error`), since its words are then not known."""
    body = "\n".join([_HEADER.sub("", definition[0], 1), *definition[1:]])
    text = "\n".join(re.sub(r"(?:^|(?<=\s))#.*", "", line) for line in _EXPANSION.sub("$", body).splitlines())
    echoes: list[str] = []
    command: list[str] = []
    pattern = False  # inside a `case` pattern, which runs nothing, up to its `)`
    for token in _TOKEN.findall(text):
        if pattern:
            pattern = token not in (")", "esac")
            continue
        if token == "in" and _head(command)[:1] == ["case"]:
            command, pattern = [], True
        elif token in (";;", "&&", "||", ";", "&", "|", "(", ")", "\n"):
            if not _prints_only_echoes(_head(command), token == "|", echoes):
                return None
            command, pattern = [], token == ";;"
        else:
            command.append(token)
    return echoes if _prints_only_echoes(_head(command), False, echoes) else None


def _head(command: list[str]) -> list[str]:
    """The command without its leading keywords and assignments."""
    while command and (command[0] in _PREFIX or re.match(r"\w+=", command[0])):
        command = command[1:]
    return command


def _prints_only_echoes(command: list[str], piped: bool, echoes: list[str]) -> bool:
    """False when `command` can print something other than a literal echo, which it adds to `echoes`."""
    if not command or piped or command[0] in _SILENT or any(re.match(r"1?>", word) for word in command):
        return True
    if command[0] != "echo" or any("$" in word for word in command[1:]):
        return False
    echoes.append(" ".join(command[1:]))
    return True


def _positional(part: tuple[str, ...]) -> bool:
    return part[0] == "param" and part[1].isdigit() and part[1] != "0"


def _is_literal(word: _Word) -> bool:
    return all(part[0] == "lit" for part in word)


def _render(word: _Word, basename: bool = False) -> str | None:
    """The word with its quotes and escapes removed, with `basename` only what follows its last `/`; None when that
    text holds an expansion."""
    tail = ""
    for part in reversed(word):
        if part[0] != "lit":
            return None
        if basename and "/" in part[1]:
            return part[1].rsplit("/", 1)[-1] + tail
        tail = part[1] + tail
    return tail
