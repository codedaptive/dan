from dan.hooks.harness_guard.literal_text import literal_text
from dan.hooks.harness_guard.quoted_literal import quoted_literal
from dan.hooks.harness_guard.stand_ins import STAND_INS

_EXPANDING = {ord(STAND_INS[c]): c for c in "$`"}


def line_literal(line: str) -> str:
    """A command line handed to an inner shell (env -S, sudo -s, sh -c, a runner) as part_target reads it: its real
    characters back (literal_text), then its braces, commas, globs and `~` protected by the line's own quotes
    (quoted_literal), while every `$` and backtick stays real. The wrappers build such lines with shlex.join, which
    single-quotes words such as xargs' `$XARGS_INPUT` placeholder, so a quote in the line does not say the inner shell
    takes a `$` literally."""
    return quoted_literal(literal_text(line)).translate(_EXPANDING)
