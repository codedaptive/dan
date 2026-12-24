"""The refusal SPEC-branch-flow-v5.5 §8 "The roles that never edit run git read-only" gives a covered role."""
from dan.hooks.zone_guard.read_only_role import read_only_role
from dan.hooks.zone_guard.read_only_setting import read_only_setting


def read_only_refusal(ctx, what: str) -> str | None:
    """The refusal of `what` for this session's role when [zone_guard] read_only_git covers it; None otherwise."""
    role = read_only_role(ctx)
    roles, malformed = read_only_setting(ctx)
    if role not in roles:
        return None
    note = ("; [zone_guard] read_only_git is malformed (not a list of strings), so the default roles hold"
            if malformed else "")
    return (f"{role} runs git read-only: {what} (SPEC-branch-flow-v5.5 §8, the roles that never edit run git "
            f"read-only; the setting is [zone_guard] read_only_git{note})")
