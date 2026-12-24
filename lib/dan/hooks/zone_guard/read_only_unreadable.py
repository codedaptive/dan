"""A line the guard cannot read, for a role SPEC-branch-flow-v5.5 §8 keeps to git reads."""
from dan.hooks.zone_guard.read_only_refusal import read_only_refusal


def read_only_unreadable(ctx) -> str | None:
    """The refusal of an unreadable line when the role is covered: the guard cannot tell whether it runs git."""
    return read_only_refusal(ctx, "the guard cannot read this line (an unclosed quote, or a `$'...'` holding an "
                                  "escaped quote), so it cannot tell whether it runs git")
