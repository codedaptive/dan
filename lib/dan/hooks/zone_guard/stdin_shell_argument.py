from collections.abc import Container

from dan.hooks.words.shell_lines import SHELL_STDIN
from dan.hooks.zone_guard.config_commands import config_commands
from dan.hooks.zone_guard.empty_su_split import empty_su_split
from dan.hooks.zone_guard.judged_part import judged_part
from dan.hooks.zone_guard.rewritten_stdin import rewritten_stdin


def stdin_shell_argument(line: str, after: list[str] | None = None, *, session: Container[str], fed: bool = False,
                         lone: bool = False) -> bool:
    readable = judged_part(line, "")
    if readable is None:
        return False
    commands, _ = config_commands(readable, after, session=session)
    for words, own, command in commands:
        if fed and rewritten_stdin(command, lone=lone):
            return True
        split = own.get(" split")
        if split == SHELL_STDIN or empty_su_split(split, words[:len(words) - len(command)]):
            return True
        for nested in (split, own.get(" shell")):
            if nested and stdin_shell_argument(nested, session=session, fed=fed, lone=lone):
                return True
    return False
