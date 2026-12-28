import re

from dan.hooks.zone_guard.interpreter_literals import interpreter_literals
from dan.hooks.zone_guard.shows_write import shows_write
from dan.hooks.zone_guard.write_calls import WRITE_CALLS
from dan.hooks.zone_guard.write_mode import WRITE_MODE

_QUOTE = re.compile(r"['\"]")
_OPTIONAL_PAREN = r"(?:\s*\(\s*|\s+)"
_CALL = {
    family: re.compile(WRITE_CALLS[family].pattern
                       + (_OPTIONAL_PAREN if family in ("ruby", "perl") else r"\s*\(\s*")
                       + r"(?P<source>(?:[^,();]|\([^()]*\))+,\s*)?(?:(?:src|dst)\s*=\s*)?\Z")
    for family in ("python", "node", "ruby", "perl")
}
_NEXT_PATH = re.compile(r"\s*,\s*(?:dst\s*=\s*)?\Z")
_OPEN = re.compile(r"\bopen\s*\(\s*(?:file\s*=\s*)?\Z")
_RUBY_OPEN = re.compile(r"\b(?:open|File\.new)" + _OPTIONAL_PAREN + r"\Z")
_PATH_WRITE = re.compile(r"\s*\)\s*(?:" + WRITE_CALLS["path"].pattern + r"|\.open\(\s*" + WRITE_MODE.pattern + ")")
_OS_WRITE = re.compile(r"\s*,[^,)]*" + WRITE_CALLS["os_flags"].pattern)
_NO_MODE = re.compile(r"\s*(?:,\s*(?:encoding|errors|newline|buffering|closefd|opener)\s*[:=][^,()]+)*,?\s*\)")
_MORE_ARGS = re.compile(r"\s*,")
_MODE = re.compile(r"""\s*,\s*(?:mode\s*[:=]\s*)?(?=['"])""")
_NODE_READ = re.compile(r"\b(?:readFileSync|readFile|createReadStream)\s*\(\s*\Z")
_PERL_MODE = re.compile(r"(>>?|<|\+[<>])(?::\S+)? *")
_NON_PATH = re.compile(r"[\s$`]|#\{|://")
_FILENAME = re.compile(r"[\w.-]*\w\.[A-Za-z0-9]{1,8}")


def _arguments(code):
    end = 0
    for literal in interpreter_literals(code):
        for quote in _QUOTE.finditer(code, end):
            if code.startswith(literal + quote[0], quote.end()):
                gap = code[end:quote.start()]
                end = quote.end() + len(literal) + 1
                yield gap, literal, end
                break


def _call_arguments(family, code):
    more = None
    for gap, literal, end in _arguments(code):
        if more and _NEXT_PATH.fullmatch(gap):
            yield gap, literal, end, True
            if more == "pair":
                more = None
            continue
        call = _CALL[family].search(gap)
        more = call.lastgroup if call else None
        if more == "mode":
            continue
        if more == "source":
            more = "many" if call.groupdict().get("mode") else None
            yield gap, literal, end, bool(more or call["pair"])
        else:
            yield gap, literal, end, bool(call)


def _path(literal):
    if ("/" in literal or _FILENAME.fullmatch(literal)) and not _NON_PATH.search(literal):
        return literal
    return None


def _perl_targets(code):
    mode = None
    for gap, literal, _, path_arg in _call_arguments("perl", code):
        if mode and gap.strip() == ",":
            if mode != "<":
                yield literal
            mode = None
            continue
        mode = None
        if match := _PERL_MODE.match(literal):
            if match.end() == len(literal):
                mode = match[1]
            elif match[1] != "<":
                yield literal[match.end():]
        elif path_arg:
            yield literal
        else:
            yield _path(literal)


def _open_target(code, literal, end, arguments):
    if _NO_MODE.match(code, end):
        return None
    if mode := _MODE.match(code, end):
        arg = next(arguments, None)
        if WRITE_MODE.match(code, mode.end()):
            return literal
        if arg and arg[1] in ("r", "rb", "rt"):
            return None
    return _path(literal)


def _python_target(gap, code, literal, end, arguments):
    if re.search(r"\.(?:rename|symlink_to|hardlink_to)\s*\(\s*(?:target\s*=\s*)?\Z", gap):
        return literal
    if re.search(r"\bPath\s*\(\s*\Z", gap) and _PATH_WRITE.match(code, end):
        return literal
    if re.search(r"\bos\.open\s*\(\s*\Z", gap) and _OS_WRITE.match(code, end):
        return literal
    if _OPEN.search(gap):
        return _open_target(code, literal, end, arguments)
    return _path(literal)


def _targets(family, code):
    if family == "perl":
        yield from _perl_targets(code)
        return
    arguments = _call_arguments(family, code)
    for gap, literal, end, path_arg in arguments:
        if path_arg:
            yield literal
        elif family == "python":
            yield _python_target(gap, code, literal, end, arguments)
        elif family == "ruby" and _RUBY_OPEN.search(gap):
            if _MORE_ARGS.match(code, end):
                yield _open_target(code, literal, end, arguments)
        elif family != "node" or not _NODE_READ.search(gap):
            yield _path(literal)


def interpreter_write_targets(family: str, code: str) -> list[str]:
    if not shows_write(family, code):
        return []
    return [path for path in _targets(family, code) if path]
