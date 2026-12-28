from collections.abc import Iterator, Mapping

from dan.hooks.zone_guard.no_quotes import NO_QUOTES
from dan.hooks.zone_guard.shell_rewrites import shell_rewrites


def _unquoted_rewrite(word: str, whole: Mapping[str, bool]) -> bool:
    return shell_rewrites(word) and not whole.get(word)


def _letters_fix_value(word: str) -> bool:
    for letter in word[1:]:
        if letter in "$`*?[{":
            return False
        if letter in "dnOsuc":
            return True
        if letter == "C":
            return False
    return False


def _option_value(word: str, words: Iterator[str]) -> tuple[str, str | None]:
    for i, letter in enumerate(word[1:], 1):
        if letter not in "dnOsuCc":
            continue
        attached = word[i + 1:]
        if attached:
            return letter, attached if letter == "C" else None
        return letter, next(words, None)
    return "", None


def mapfile_operand(args: list[str], whole: Mapping[str, bool] = NO_QUOTES) -> list[str]:
    words = iter(args)
    operand = "MAPFILE"
    callbacks = []
    rewriting = []
    for word in words:
        if word == "--":
            operand = next(words, operand)
            break
        if word == "-" or not word.startswith("-"):
            operand = word
            break
        if shell_rewrites(word):
            kept = [] if whole.get(word) and _letters_fix_value(word) else [word]
            return [*callbacks, *rewriting, *kept, *words]
        letter, value = _option_value(word, words)
        if value is None:
            continue
        if letter == "C":
            callbacks.append(value)
        elif _unquoted_rewrite(value, whole):
            rewriting.append(value)
    return [operand, *callbacks, *rewriting]
