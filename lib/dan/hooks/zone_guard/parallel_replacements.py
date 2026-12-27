import re

from dan.hooks.words.long_option import long_option

_PERL = re.compile(r"\{\d*=\s*\d*(.*?)=\}", re.S)
_FIELD = r"((?:[^/\\]|\\.)*)/"
_EDIT = re.compile(r"\s*(s|tr|y)/" + _FIELD + _FIELD + r"([a-zA-Z]*)\s*(?:;|\Z)", re.S)
_CODE = r"\((?:\?\??|\*)\{|@"
_PATTERN_CODE = re.compile(_CODE + r"|\$(?![0-9&)|]|\Z)")
_REPLACEMENT_CODE = re.compile(_CODE + r"|\$(?![0-9&])")
_DEFAULT = r"\{\d*\}"
_STANDARD = r"\{\d*(?:/|//|#|%|\.|/\.)\}"
_ARGUMENT = r"""[^\s'"{}`$;&|<>()]"""
_PLUS = (
    r"\{\d*(?:\+/|\+\.{1,3}|/?\.{2,3}|##|0[%#]|[hsua]grp|choose_k|uniq"
    r"|:-?\d+(?::-?\d+)?|(?::-|[#%^,])" + _ARGUMENT + r"+|/" + _ARGUMENT + r"+/" + _ARGUMENT + r"*)\}"
)


def _readable(body):
    body = body.rstrip()
    if not body or "`" in body:
        return False
    start = 0
    while start < len(body):
        edit = _EDIT.match(body, start)
        if not edit:
            return False
        op, pattern, replacement, flags = edit.groups()
        if op == "s" and ("e" in flags or _PATTERN_CODE.search(pattern) or _REPLACEMENT_CODE.search(replacement)):
            return False
        start = edit.end()
    return True


def _short_takes_next(word, valued, optional):
    for index, letter in enumerate(word[1:], 2):
        if letter in valued or letter in optional:
            return letter in valued and index == len(word)
    return False


def _replacement_options(options, longs, valued, optional):
    values = []
    plus = False
    words = iter(options)
    for word in words:
        if not word.startswith("--"):
            if _short_takes_next(word, valued, optional):
                next(words, None)
            continue
        name, eq, value = word.partition("=")
        option = long_option(name, longs)
        if option and not eq and longs[option] in valued:
            value = next(words, "")
        if option == "--rpl":
            values.append(value)
        if option == "--plus":
            plus = True
    return values, plus


def _tag_patterns(values, replace):
    tags = [re.escape(replace)] if replace else []
    for value in values:
        fields = value.split(None, 1)
        if len(fields) != 2 or "(" in fields[0] or not _readable(fields[1]):
            return None
        tag = fields[0]
        if tag.startswith("{") and tag.endswith("}"):
            tags.append(r"\{\d*" + re.escape(tag[1:]))
        else:
            tags.append(re.escape(tag))
    return sorted(tags, key=len, reverse=True)


def parallel_replacements(line: str, options: list[str], longs: dict[str, str], valued: str,
                          optional: str, replace: str | None) -> tuple[re.Pattern[str], re.Pattern[str]] | None:
    """Return possible replacements to fill and certain ones that prevent appending input, or None if unread."""
    if any(not _readable(body) for body in _PERL.findall(line)):
        return None
    values, plus = _replacement_options(options, longs, valued, optional)
    tags = _tag_patterns(values, replace)
    if tags is None:
        return None
    possible = [_PERL.pattern, _STANDARD, _DEFAULT, _PLUS, *tags]
    certain = [_PERL.pattern, _STANDARD, *tags]
    if not replace:
        certain.append(_DEFAULT)
    if plus:
        certain.append(_PLUS)
    return re.compile("|".join(possible), re.S), re.compile("|".join(certain), re.S)
