from collections import deque
from collections.abc import Iterator

from dan.hooks.words.long_option import long_option

_SED_FLAGS = set("quiet silent debug binary follow-symlinks in-place null-data zero-terminated posix "
                 "regexp-extended separate sandbox unbuffered help version".split())
_SED_VALUES = {"expression": "e", "file": "f", "line-length": "l"}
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
_SUFFIX = {"sed": "iI", "gsed": "i"}
_SHORT_FLAGS = {"sed": "bnErsuzal", "gsed": "bnErsuz", "sort": "bCcdfghiMmnRrsuVz", "uniq": "cdiuDz"}


def _take(words):
    return words.popleft() if words else ""


def _takes_value(cmd, key, tail, words):
    if cmd == "sed" and key == "l":
        return tail.isdigit() if tail else bool(words) and words[0].isdigit()
    return key in _VALUES[cmd].values()


def _short(cmd, word, words):
    for index, key in enumerate(word[1:], 2):
        if key in _SUFFIX.get(cmd, ""):
            return key, word[index:]
        if _takes_value(cmd, key, word[index:], words):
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
    """Yield options and operands in order, optionally recording each value's index in args."""
    words = deque(args)
    for option in _options(cmd, words):
        if positions is not None:
            positions.append(len(args) - len(words) - 1)
        yield option
