import re

from dan.hooks.zone_guard.program_text_index import program_text_index
from dan.hooks.zone_guard.shows_write import shows_write

_LITERAL = re.compile(r""""((?:[^"\\]|\\.)*)"|'((?:[^'\\]|\\.)*)'""", re.DOTALL)
_PERL_MODE = re.compile(r"^(?:>>?|\+[<>]) *")
_NON_PATH = re.compile(r"[\s$`]|#\{|://")


def interpreter_write_targets(cmd: str, words: list[str]) -> list[str]:
    index = program_text_index(cmd, words)
    if index is None or not shows_write(words[index]):
        return []
    targets = []
    for double, single in _LITERAL.findall(words[index]):
        path = _PERL_MODE.sub("", double or single)
        if ("/" in path or "." in path) and not _NON_PATH.search(path):
            targets.append(path)
    return targets
