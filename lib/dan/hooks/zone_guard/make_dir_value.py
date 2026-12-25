from collections.abc import Mapping

from dan.hooks.words.deny import deny
from dan.hooks.zone_guard.known_value import known_value
from dan.hooks.zone_guard.substitution_spans import SUBSTITUTION


def make_dir_value(ctx, d: str, variables: Mapping[str, str]) -> str | None:
    """The folder make's DIR `d` names in a lane session (known_value, from `variables`); None when it holds an unknown
    variable, left to make. A command substitution known_value cannot read is refused: `$(...)`, backticks, the `$`
    tokens() leaves at the end of an unquoted one, or the word substitution_spans puts in its place."""
    value = known_value("DIR", d, variables, ctx.state.TOP_LEVEL_COMMAND or "")
    substituted = d.endswith("$") or any(mark in d for mark in ("$(", "`", SUBSTITUTION))
    if substituted and (value is None or "$" in value):
        deny("make with DIR=$(...) (a command whose output the guard cannot read); write the folder out as DIR=<path>")
    return value
