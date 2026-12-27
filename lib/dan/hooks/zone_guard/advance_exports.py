from dan.hooks.zone_guard.eval_commands import eval_commands
from dan.hooks.zone_guard.segment_prefix import ALLEXPORT, segment_prefix
from dan.hooks.zone_guard.strip_keywords import strip_keywords


def advance_exports(raw: list[str], exported: dict[str, str], literal: frozenset[str]) -> None:
    """Update `exported` to what the commands after the command `raw` inherit, read without its leading shell keywords.
    The commands of the text an eval runs count too, unless its arguments expand or the text cannot be read.
    An eval never turns allexport off for the commands after it."""
    before = ALLEXPORT in exported
    _, words = segment_prefix(strip_keywords(raw), exported, literal)
    if words[:1] != ["eval"]:
        return
    result = eval_commands(words, literal)
    if result is None:
        return
    parts, inner = result
    after = ALLEXPORT in exported
    if not before:
        exported.pop(ALLEXPORT, None)
    for part in parts:
        advance_exports(part, exported, inner)
    if after:
        exported[ALLEXPORT] = "1"
