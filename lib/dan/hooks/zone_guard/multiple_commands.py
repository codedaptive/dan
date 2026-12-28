from dan.hooks.words.shell_text import code_only
from dan.hooks.words.tokens import tokens
from dan.hooks.zone_guard.glob_qualifier_commands import glob_qualifier_commands
from dan.hooks.zone_guard.held_substitutions import held_substitutions
from dan.hooks.zone_guard.loop_condition import loop_condition
from dan.hooks.zone_guard.segments import segments


def _before_qualifier(cmd, toks, first):
    close = code_only(cmd).find(')')
    prefix = cmd[:close + 1]
    return (toks[len(first)] != '(' or not glob_qualifier_commands(prefix)
            or len(segments(tokens(prefix))) != 2 or bool(held_substitutions(prefix)))


def multiple_commands(cmd: str, *, qualifier: bool = False) -> bool:
    """Whether another command can precede the first expansion of this kind."""
    try:
        toks = tokens(cmd)
        parts = segments(toks)
        if len(parts) <= 1:
            return False
        if loop_condition(toks) == 0 or any(word in ('<(', '>(') for word in parts[0]):
            return True
        if qualifier:
            return _before_qualifier(cmd, toks, parts[0])
        return next(iter(held_substitutions(cmd)), None) != 0
    except ValueError:
        return True
