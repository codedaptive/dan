import re
from collections.abc import Iterator

from dan.hooks.zone_guard.resolve import resolve

_MAKE_VALUE_LETTERS = "CfIoWE"
_MAKE_NUMBER_LETTERS = "jl"
_MAKE_VALUE_LONGS = {
    "directory": "C", "file": "f", "makefile": "f", "include-dir": "I", "old-file": "o", "assume-old": "o",
    "what-if": "W", "new-file": "W", "assume-new": "W", "eval": "E",
}
_MAKE_LONGS = {
    *_MAKE_VALUE_LONGS, "always-make", "check-symlink-times", "debug", "dry-run", "environment-overrides", "help",
    "ignore-errors", "jobs", "jobserver-auth", "jobserver-style", "just-print", "keep-going", "load-average",
    "max-load", "no-builtin-rules", "no-builtin-variables", "no-keep-going", "no-print-directory", "no-silent",
    "output-sync", "print-data-base", "print-directory", "question", "quiet", "recon", "shuffle", "silent", "stop",
    "touch", "trace", "version", "warn-undefined-variables",
}
_MAKE_REF = r"\$(?:\((?:[^()]|\([^()]*\))*\)|\{(?:[^{}]|\{[^{}]*\})*\})"
_MAKE_VAR_RE = re.compile(rf"\s*((?>{_MAKE_REF}|[^\s:#=])+?)\s*(?::{{1,3}}|[+?!])?=(.*)", re.DOTALL)
_DEFINE_RE = re.compile(r"\bdefine\s+([^\s=:+?!]+)")
_FLAG_VARS = ("MAKEFLAGS", "GNUMAKEFLAGS")
_EVAL_WORD = "eval word"
_FLAGS_VALUE_END = re.compile(r"(?<!\\)\s")
_EVAL_VALUE_END = re.compile(r"(?<!\\)#|\n")


def _split_long(word: str) -> tuple[str, str | None]:
    """Return the value-taking letter a long option means, or "", and its attached value, or None."""
    name, equals, value = word[2:].partition("=")
    matches = [name] if name in _MAKE_LONGS else [known for known in _MAKE_LONGS if known.startswith(name)]
    letter = _MAKE_VALUE_LONGS.get(matches[0], "") if len(matches) == 1 else ""
    return letter, value if equals else None


def _split_short(word: str) -> tuple[str, str | None]:
    """Return the first value-taking letter of a short option word, or "", and the rest of the word, or None."""
    for at, letter in enumerate(word[1:], 2):
        if letter in _MAKE_VALUE_LETTERS + _MAKE_NUMBER_LETTERS:
            return letter, word[at:] or None
    return "", None


def _read_make_option(args: list[str], i: int) -> tuple[str, str | None, int]:
    """Return the value-taking letter the option word means, or "", its value, or None, and the words consumed."""
    letter, value = (_split_long if args[i].startswith("--") else _split_short)(args[i])
    if not letter or value is not None or i + 1 == len(args):
        return letter, value, 1
    following = args[i + 1]
    if letter in _MAKE_NUMBER_LETTERS and not following.isdigit():
        return letter, None, 1
    return letter, following, 2


def _make_words(args: list[str]) -> Iterator[tuple[str, str | None, str | None]]:
    """Yield each word with its option letter and value; the letter is None for a word that is not an option.

    `--` is not yielded, and no word after it is an option. The word after a bare eval option is its value and is
    also yielded with the letter _EVAL_WORD, never as an option.
    """
    i = 0
    while i < len(args):
        if args[i] == "--":
            yield from ((word, None, None) for word in args[i + 1:])
            return
        letter, value, width = _read_make_option(args, i) if args[i].startswith("-") else (None, None, 1)
        yield args[i], letter, value
        if letter == "E" and width == 2:
            yield args[i + 1], _EVAL_WORD, None
        i += width


def _make_start_dir(ctx, args: list[str], cwd: str | None) -> str | None:
    """Use the lane worktree for unknown cwd unless a directory option is present."""
    if cwd is None and not any(letter == "C" and value is not None for _, letter, value in _make_words(args)):
        return ctx.SWT
    return cwd


def _whole_assignment(text: str) -> list[tuple[str, str]]:
    """Return the name and value of a text that is one assignment, or nothing."""
    found = _MAKE_VAR_RE.fullmatch(text)
    return [(found[1], found[2])] if found else []


def _first_line_assignment(text: str) -> list[tuple[str, str]]:
    """Return the name and value of an eval text whose first line, up to an unescaped `#`, is one assignment, or
    nothing."""
    return _whole_assignment(_EVAL_VALUE_END.split(text, maxsplit=1)[0])


def _text_assignments(text: str, value_end: re.Pattern[str]) -> list[tuple[str, str | None]]:
    """Return every variable the makefile or flags text assigns, with its value up to value_end, or defines, with
    None. An assignment starts the text or follows a blank, `;` or the `:` of a target."""
    starts = [0, *(gap.end() for gap in re.finditer(r"[\s;:]", text))]
    assigned = (_MAKE_VAR_RE.match(text, start) for start in starts)
    return [*((found[1], value_end.split(found[2], maxsplit=1)[0].strip()) for found in assigned if found),
            *((name, None) for name in _DEFINE_RE.findall(text))]


def parse_make_args(ctx, args: list[str], cwd: str | None, envs: dict[str, str]
                    ) -> tuple[str | None, list[tuple[str, str | None]], list[str], list[str], set[str]]:
    """Return directory, every variable set, targets, the makefiles named and the names a scoped target may rely on.

    Options are read as GNU make reads them: short ones may be clustered, long ones shortened to a unique prefix.
    Resolve successive directory options against the directory reached so far, and each makefile against the last
    one, since make changes directory before it reads any. A makefile `-` is /dev/stdin.
    The variables set are those of envs, the words and the texts: the evals, the MAKEFLAGS and GNUMAKEFLAGS values and
    the targets. One set twice is listed twice. A value ends at an unescaped blank in the flags values, and at an
    unescaped `#` or a newline in the other texts. The word after a bare eval option is a target when its first line
    is not an assignment. A scoped target may rely on a name from envs or a plain word, and on DIR when an eval's
    first line or a word of a flags value assigns it.
    """
    mdir, assigned, given = _make_start_dir(ctx, args, cwd), [*envs.items()], set(envs)
    targets, makefiles, evals = [], [], []
    for word, letter, value in _make_words(args):
        if letter in (None, _EVAL_WORD):
            found = _first_line_assignment(word) if letter == _EVAL_WORD else _whole_assignment(word)
            assigned += found
            if not found:
                targets.append(word)
            elif letter is None:
                given.add(found[0][0])
        elif value is None:
            continue
        elif letter == "C":
            mdir = resolve(ctx, value, mdir)
        elif letter == "f":
            makefiles.append(value)
        elif letter == "E":
            evals.append(value)
            found = _first_line_assignment(value)
            assigned += found
            given |= {"DIR"} & {name for name, _ in found}
    flags = [value for name, value in assigned if name in _FLAG_VARS]
    flag_words = [word for text in flags for word in _FLAGS_VALUE_END.split(text)]
    given |= {"DIR"} & {name for word in flag_words for name, _ in _whole_assignment(word)}
    texts = [*((text, _EVAL_VALUE_END) for text in (*evals, *targets)), *((text, _FLAGS_VALUE_END) for text in flags)]
    assigned += [pair for text, end in texts for pair in _text_assignments(text, end)]
    paths = ["/dev/stdin" if f == "-" else resolve(ctx, f, mdir) for f in makefiles]
    return mdir, assigned, targets, paths, given
