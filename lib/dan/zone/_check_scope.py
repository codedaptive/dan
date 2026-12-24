"""The key a clean check result is kept under."""

from dan.paths.env_name import env_name
from dan.zone.run_group import test_group


def _check_scope(base, target, every_group, *, ports):
    """The key a clean result is kept under: the normalized DIR (CCDAN_OWNS at the root), group and target
    (no group or target part when _group_blind)."""
    scope = base
    if scope == ".":
        scope += " owns=" + ports.env.get(env_name("CODETEAM_OWNS"), "")
    if _group_blind(target, ports=ports):
        return scope
    if every_group:
        scope += " group=all"
    elif test_group(ports.env) != "unit":
        scope += " group=" + test_group(ports.env)
    if target is not None:
        scope += " target=" + target
    return scope


def _group_blind(target, *, ports):
    """True when the team declares (ZONE_CHECK_GROUP_BLIND=1) that its ZONE_CHECK_CMD does not read GROUP, so a clean
    check of one group answers for every group. Declared, not read from the command text: a script the command names
    can read GROUP unseen. With no ZONE_CHECK_CMD the check is `make check`, which can read GROUP; a target replaces
    ZONE_CHECK_CMD with cargo check. Either way groups stay apart."""
    return (target is None and ports.env.get("ZONE_CHECK_GROUP_BLIND") == "1"
            and bool(ports.env.get("ZONE_CHECK_CMD")))
