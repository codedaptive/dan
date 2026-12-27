import re

from dan.hooks.zone_guard.interpreter_family import interpreter_family
from dan.hooks.zone_guard.interpreter_literals import interpreter_literals
from dan.hooks.zone_guard.program_text import program_text
from dan.hooks.zone_guard.shows_write import shows_write

_PERL_MODE = re.compile(r"^(?:>>?|\+[<>]) *")
_NON_PATH = re.compile(r"[\s$`]|#\{|://")
_FILENAME = re.compile(r"[\w.-]*\w\.[A-Za-z0-9]{1,8}")


def interpreter_write_targets(cmd: str, words: list[str]) -> list[str]:
    cmd = interpreter_family(cmd)
    program = program_text(cmd, words)
    if not program or not shows_write(cmd, program[1]):
        return []
    targets = []
    for literal in interpreter_literals(program[1]):
        path = _PERL_MODE.sub("", literal) if cmd == "perl" else literal
        if ("/" in path or _FILENAME.fullmatch(path)) and not _NON_PATH.search(path):
            targets.append(path)
    return targets
