from collections.abc import Iterator, Sequence

from dan.hooks.words.long_option import long_option
from dan.hooks.zone_guard.glued_tilde import glued_tilde

_TAKES_VALUE = "pC"
_LONG_VALUE = {"--exclude", "--include", "--whitespace", "--directory", "--build-fake-ancestor"}
_LONG_ALL = (*_LONG_VALUE, "--binary", "--index", "--ignore-space-change", "--ignore-whitespace")


def _option(word: str, remaining: Iterator[str]) -> tuple[str | None, str | None]:
    if word.startswith("--"):
        name, eq, value = word.partition("=")
        option = long_option(name, _LONG_ALL)
        if option not in _LONG_VALUE:
            return None, None
        if eq:
            return option, glued_tilde(value) if option == "--directory" else value
        return option, next(remaining, None)
    for i, letter in enumerate(word[1:], 1):
        if letter in _TAKES_VALUE:
            return letter, word[i + 1:] or next(remaining, None)
    return None, None


def git_apply_args(args: Sequence[str]) -> tuple[list[str], str | None, str]:
    """Return git apply's patch files, last -p value and --directory root."""
    files, p, root = [], None, ""
    remaining = iter(args)
    for word in remaining:
        if word == "--":
            files.extend(remaining)
            break
        if word == "-" or not word.startswith("-"):
            files.append(word)
            continue
        option, value = _option(word, remaining)
        if value is None:
            continue
        if option == "p":
            p = value
        elif option == "--directory":
            root = value
    return files, p, root
