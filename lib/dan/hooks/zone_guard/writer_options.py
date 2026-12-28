from collections import deque
from collections.abc import Iterator

from dan.hooks.words.long_option import long_option
from dan.hooks.words.sed_long_options import SED_LONG_OPTIONS
from dan.hooks.words.sed_short_option import sed_short_option

_SED_VALUES = {"expression": "e", "file": "f", "line-length": "l"}
_SED_FLAGS = SED_LONG_OPTIONS.difference(_SED_VALUES)
_FLAGS = {
    "sed": _SED_FLAGS,
    "gsed": _SED_FLAGS,
    "sort": set("ignore-leading-blanks dictionary-order ignore-case general-numeric-sort ignore-nonprinting "
                "month-sort human-numeric-sort numeric-sort random-sort reverse version-sort check merge "
                "stable unique debug zero-terminated help version".split()),
    "uniq": set("count repeated all-repeated group ignore-case unique zero-terminated help version".split()),
}
_VALUES = {
    "sed": _SED_VALUES,
    "gsed": _SED_VALUES,
    "sort": {"output": "o", "buffer-size": "S", "compress-program": "compress-program", "field-separator": "t",
             "files0-from": "files0-from", "key": "k", "parallel": "parallel", "random-source": "random-source",
             "sort": "sort", "temporary-directory": "T", "batch-size": "batch-size"},
    "uniq": {"skip-fields": "f", "skip-chars": "s", "check-chars": "w"},
}
_SHORT_FLAGS = {"sort": "bCcdfghiMmnRrsuVz", "uniq": "cdiuDz"}


def _take(words):
    return words.popleft() if words else ""


def _short(cmd, word, words):
    if cmd in ("sed", "gsed"):
        option = sed_short_option(cmd, word, words[0] if words else None)
        if option is None:
            return None
        key, value, takes_next = option
        if takes_next and key in ("e", "f", "l") and words:
            words.popleft()
        return key, value
    for index, key in enumerate(word[1:], 2):
        if key in _VALUES[cmd].values():
            return key, word[index:] or _take(words)
        if key not in _SHORT_FLAGS[cmd]:
            return "unknown", word
    return None


def _long(cmd, word, words):
    values = _VALUES[cmd]
    prefix, equal, value = word[2:].partition("=")
    name = long_option(prefix, _FLAGS[cmd] | values.keys())
    if name is None:
        yield "unknown", word
    elif name == "in-place":
        yield name, value
    elif name in values:
        yield values[name], value if equal else _take(words)


def _options(cmd, words):
    operands = False
    while words:
        word = words.popleft()
        if operands or word == "-" or not word.startswith("-"):
            yield "operand", word
        elif word == "--":
            operands = True
        elif word.startswith("--"):
            yield from _long(cmd, word, words)
        elif option := _short(cmd, word, words):
            yield option


def writer_options(cmd: str, args: list[str], *, positions: list[int] | None = None) -> Iterator[tuple[str, str]]:
    words = deque(args)
    for option in _options(cmd, words):
        if positions is not None:
            positions.append(len(args) - len(words) - 1)
        yield option
