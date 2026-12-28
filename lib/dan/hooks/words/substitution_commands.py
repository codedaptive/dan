from dan.hooks.words.house_heredoc import house_heredoc
from dan.hooks.words.shell_reader import ShellReader
from dan.hooks.words.substitution_scan import SubstitutionScan
from dan.hooks.words.tokens import tokens


def substitution_commands(cmd: str, inner: str, read: bool = True) -> list[str]:
    """Judge the inner command and, unless placed in a text slot, its here-doc bodies under the same bindings; with
    `read`, a body tokens() cannot read raises ValueError here."""
    commands = [inner]
    if "<<" not in inner:
        return commands
    scan = SubstitutionScan(inner)
    scan.code(nested=False)
    start = cmd.find(inner) if cmd.count(inner) == 1 and scan.cmd == inner else -1
    for opener, left, right, _ in scan.bodies:
        if start >= 0 and (m := ShellReader.HEREDOC.match(cmd, start + opener)) and house_heredoc(cmd, m, start):
            continue
        body = scan.cmd[left:right]
        if read:
            tokens(body)
        commands.append(body)
    return commands
