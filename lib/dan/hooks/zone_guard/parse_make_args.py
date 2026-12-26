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
_MAKE_VAR_RE = re.compile(r"\s*([^\s:#=$]+?)\s*(?::{1,3}|[+?!])?=(.*)", re.DOTALL)
_DEFINE_RE = re.compile(r"\bdefine\s+(\S+)")
_FLAG_VARS = ("MAKEFLAGS", "GNUMAKEFLAGS")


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
    also yielded as a plain word, never as an option.
    """
    i = 0
    while i < len(args):
        if args[i] == "--":
            yield from ((word, None, None) for word in args[i + 1:])
            return
        letter, value, width = _read_make_option(args, i) if args[i].startswith("-") else (None, None, 1)
        yield args[i], letter, value
        if letter == "E" and width == 2:
            yield args[i + 1], None, None
        i += width


def _make_start_dir(ctx, args: list[str], cwd: str | None) -> str | None:
    """Use the lane worktree for unknown cwd unless a directory option is present."""
    if cwd is None and not any(letter == "C" and value is not None for _, letter, value in _make_words(args)):
        return ctx.SWT
    return cwd


def _assigned_names(text: str) -> set[str]:
    """Return every variable name the makefile or flags text assigns or defines."""
    starts = [0, *(gap.end() for gap in re.finditer(r"[\s;]", text))]
    assigned = (_MAKE_VAR_RE.match(text, start) for start in starts)
    return {found.group(1) for found in assigned if found} | set(_DEFINE_RE.findall(text))


def parse_make_args(ctx, args: list[str], cwd: str | None, envs: dict[str, str]
                    ) -> tuple[str | None, dict[str, str], list[str], list[str], set[str]]:
    """Return directory, variables, targets, the makefiles named and every variable name the call sets.

    Options are read as GNU make reads them: short ones may be clustered, long ones shortened to a unique prefix.
    Resolve successive directory options against the directory reached so far, and each makefile against the last
    one, since make changes directory before it reads any. A makefile `-` is /dev/stdin.
    The names set are the variables' own and those assigned inside MAKEFLAGS, GNUMAKEFLAGS and eval text.
    """
    mdir, vars_, targets, makefiles, evals = _make_start_dir(ctx, args, cwd), dict(envs), [], [], []
    for word, letter, value in _make_words(args):
        if letter == "C" and value is not None:
            mdir = resolve(ctx, value, mdir)
        elif letter == "f" and value is not None:
            makefiles.append(value)
        elif letter == "E" and value is not None:
            evals.append(value)
        elif letter is None:
            assigned = _MAKE_VAR_RE.fullmatch(word)
            if assigned:
                vars_[assigned.group(1)] = assigned.group(2)
            else:
                targets.append(word)
    texts = [*evals, *(vars_.get(flag, "") for flag in _FLAG_VARS)]
    set_names = set(vars_).union(*map(_assigned_names, texts))
    paths = ["/dev/stdin" if f == "-" else resolve(ctx, f, mdir) for f in makefiles]
    return mdir, vars_, targets, paths, set_names
