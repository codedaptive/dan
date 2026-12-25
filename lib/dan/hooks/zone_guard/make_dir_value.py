from collections.abc import Mapping

from dan.hooks.words.deny import deny
from dan.hooks.words.shell_value import shell_value
from dan.hooks.zone_guard.mktemp_value import mktemp_value


def make_dir_value(ctx, d: str, variables: Mapping[str, str]) -> str | None:
    """The folder make's DIR `d` names in a lane session, its variables expanded from `variables` (shell_value); None
    when one is unknown and left to make. A command substitution (`$(...)`, backticks, or the `$` tokens() leaves at
    the end of an unquoted one) is the folder a plain `$(mktemp -d ...)` makes (mktemp_value); any other is refused."""
    if not (d.endswith("$") or "$(" in d or "`" in d):
        return shell_value(d, variables)
    folder = mktemp_value("DIR", d, ctx.state.TOP_LEVEL_COMMAND or "", variables)
    if folder is None:
        deny("make with DIR=$(...) (a command whose output the guard cannot read); write the folder out as DIR=<path>")
    return folder
