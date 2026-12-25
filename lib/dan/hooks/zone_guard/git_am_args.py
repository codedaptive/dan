from collections.abc import Iterator, Sequence
from itertools import islice

from dan.hooks.words.long_option import long_option
from dan.hooks.zone_guard.git_apply_args import git_apply_args

_SESSION = {"--continue", "--skip", "--abort", "--quit", "--resolved", "--retry", "--allow-empty",
            "--show-current-patch", "--help"}
_AM_VALUE = {"--patch-format", "--resolvemsg", "--quoted-cr", "--empty"}
_APPLY_VALUE = {"--directory", "--exclude", "--include", "--whitespace"}
_LONG_ALL = (*_SESSION, *_AM_VALUE, *_APPLY_VALUE)


def _long(word: str, remaining: Iterator[str]) -> list[str] | None:
    name, eq, _ = word.partition("=")
    option = long_option(name, _LONG_ALL)
    if option in _SESSION:
        return None
    value = [] if eq or option not in _AM_VALUE | _APPLY_VALUE else list(islice(remaining, 1))
    return [] if option in _AM_VALUE else [word, *value]


def _short(word: str, remaining: Iterator[str]) -> list[str] | None:
    for i, letter in enumerate(word[1:], 1):
        if letter == "r":
            return None
        if letter == "S":
            return [word[:i]] if i > 1 else []
        if letter in "pC":
            return [word] if word[i + 1:] else [word, *islice(remaining, 1)]
    return [word]


def git_am_args(args: Sequence[str]) -> tuple[list[str], str | None, str] | None:
    """Return git am's patch files, last -p value and --directory root; None when it reads no new patch."""
    kept: list[str] = []
    remaining = iter(args)
    for word in remaining:
        if word in ("--", "--end-of-options"):
            kept += ["--", *remaining]
            break
        if word == "-" or not word.startswith("-"):
            kept.append(word)
            continue
        words = _long(word, remaining) if word.startswith("--") else _short(word, remaining)
        if words is None:
            return None
        kept += words
    return git_apply_args(kept)
