from dan.hooks.words.house_heredoc import house_heredoc
from dan.hooks.words.substitution_scan import SubstitutionScan
from dan.hooks.words.tokens import _HEREDOC, tokens


def substitution_commands(cmd: str, inner: str) -> list[str]:
    """Judge the inner command and, unless placed in a text slot, its here-doc bodies under the same bindings."""
    commands = [inner]
    if "<<" not in inner:
        return commands
    scan = SubstitutionScan(inner)
    scan.code(nested=False)
    start = cmd.find(inner) if cmd.count(inner) == 1 and scan.cmd == inner else -1
    for opener, left, right in scan.bodies:
        if start >= 0 and (m := _HEREDOC.match(cmd, start + opener)) and house_heredoc(cmd, m, start):
            continue
        body = scan.cmd[left:right]
        tokens(body)
        commands.append(body)
    return commands
