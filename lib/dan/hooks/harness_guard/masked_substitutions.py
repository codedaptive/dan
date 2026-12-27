import re

from dan.hooks.words.backtick_span import backtick_span
from dan.hooks.words.substitution_commands import substitution_commands
from dan.hooks.words.substitution_scan import SubstitutionScan
from dan.hooks.words.substitutions import substitutions

# What a masked substitution's text becomes: a `$` expansion shell_value never knows (no name an assignment could
# set, so a later `NAME=` cannot make it known), holding no quote, `#`, glob character or `$(`, so the line around it
# reads as before.
MASK = "$-"
_STARTS = re.compile(r"\$\(|`")


def masked_substitutions(cmd: str) -> tuple[str, list[str]]:
    """(`cmd` with each outermost command substitution substitutions() finds replaced by MASK, those inner commands in
    order with their non-message here-doc bodies). The substitution's output is text the guard cannot know, and its command is judged on its own
    (bash_target.py, line_target.py), so its text is not read again as words of the line. A span is masked only where masking it leaves
    substitutions() finding exactly the others (_span): one the guard cannot place in the text (a backslash-newline
    bash joins inside it) stays as written, to be judged as words too, which can only over-refuse. Raises what
    substitutions() raises."""
    inners = substitutions(cmd)
    commands = [line for inner in inners for line in substitution_commands(cmd, inner)]
    kept, cursor = [], 0
    for k, inner in enumerate(inners):
        span = _span(cmd, cursor, inner, kept + inners[k + 1:])
        if span is None:
            kept.append(inner)
            continue
        cmd = cmd[:span[0]] + MASK + cmd[span[1]:]
        cursor = span[0] + len(MASK)
    return cmd, commands


def _span(cmd, cursor, inner, rest):
    """(start, end) of the `$( )` or backtick span from `cursor` on whose inner text is `inner` and whose masking
    leaves substitutions() reading `rest`, or None."""
    for m in _STARTS.finditer(cmd, cursor):
        end = _end(cmd, m.start(), inner)
        if end is not None and substitutions(cmd[:m.start()] + MASK + cmd[end:]) == rest:
            return m.start(), end
    return None


def _end(cmd, start, inner):
    """The index past the span opened at `start` when it reads as `inner` (a backtick's escapes read outside or inside
    double quotes), or None."""
    for dq in (False, True):
        scan = SubstitutionScan(cmd)
        scan.i = start
        try:
            got = scan.dollar(dq) if cmd.startswith("$(", start) else backtick_span(scan, dq)
        except ValueError:
            return None
        if scan.cmd == cmd and got == [inner]:
            return scan.i
    return None
