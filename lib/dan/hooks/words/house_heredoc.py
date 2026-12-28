import os
import re
import shlex

from dan.hooks.words.shell_text import code_only
from dan.hooks.words.text_slots import text_slots

_CAT = re.compile(r'(?<=[ \t])(?P<open>"\$\()[ \t]*cat[ \t]*\Z')
_CLOSE = re.compile(r'\n[ \t]*\)"(?=[ \t\n;&|<>]|\Z)')
_END = re.compile(r'[ \t]*(?:[\n;&|#]|\Z)')


def _prefix(line):
    code = code_only(line)
    if "\\" in code or "`" in code:
        return []
    start = max(code.rfind(c) for c in '\n;&|') + 1
    if any(c in code[start:] for c in '<>()#'):
        return []
    try:
        return shlex.split(line[start:])
    except ValueError:
        return []


def _text_slot(words, rest):
    if len(words) < 2:
        return False
    args = words[2:]
    index = len(args)
    args.append("message")
    if not _END.match(rest):
        args.append("more")
    return index in text_slots(os.path.basename(words[0]), words[1], args)


def house_heredoc(cmd: str, m: re.Match[str]) -> int | None:
    if not m['quote'] and '\\' not in cmd[m.start():m.start('word')]:
        return None
    if cmd[m.end('word') + len(m['quote']):cmd.index('\n', m.start())].strip(' \t'):
        return None
    cat = _CAT.search(cmd, 0, m.start())
    close = _CLOSE.match(cmd, m.end())
    if not cat or not close:
        return None
    if not _text_slot(_prefix(cmd[:cat.start()]), cmd[close.end():]):
        return None
    return cat.end('open')
