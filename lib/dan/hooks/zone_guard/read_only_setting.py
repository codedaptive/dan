"""The manifest's [zone_guard] read_only_git: the agent keys that run git read-only."""
from dan.hooks.zone_guard.manifest_table import manifest_table

_DEFAULT_ROLES = frozenset({
    "change-reviewer", "spec-guard-check", "preflight-checker",
    "root-cause-investigator", "test-scout", "security-reviewer",
})


def read_only_setting(ctx) -> tuple[frozenset[str], bool]:
    """The roles covered, and whether the setting is malformed (the default roles then hold)."""
    table = manifest_table(ctx).get("zone_guard")
    if not isinstance(table, dict) or "read_only_git" not in table:
        return _DEFAULT_ROLES, False
    roles = table["read_only_git"]
    if isinstance(roles, list) and all(isinstance(role, str) for role in roles):
        return frozenset(roles), False
    return _DEFAULT_ROLES, True
