"""The key a clean check result is kept under."""
import os

from zone_tool.run_group import test_group


def _check_scope(base, target, every_group):
    """The key a clean result is kept under: the normalized DIR (CODETEAM_OWNS at the root), group and target
    (no group or target part when _group_blind)."""
    scope = base
    if scope == ".":
        scope += " owns=" + os.environ.get("CODETEAM_OWNS", "")
    # A GROUP can declare more targets (moot's Package.swift declares its integration and validation test targets
    # only for their GROUP), so a check of every group the package has a test folder for, or of a run whose group is
    # not unit, has that in its scope: a clean check of one group never answers for another (Orc-Moot #3982), unless
    # the team declares its ZONE_CHECK_CMD group-blind (_group_blind), which keeps one scope per DIR.
    if _group_blind(target):
        return scope
    if every_group:
        scope += " group=all"
    elif test_group() != "unit":
        scope += " group=" + test_group()
    # A cross check's clean result never answers a native check, or a check for another triple.
    if target is not None:
        scope += " target=" + target
    return scope


def _group_blind(target):
    """True when the team declares (ZONE_CHECK_GROUP_BLIND=1) that its ZONE_CHECK_CMD does not read GROUP, so a clean
    check of one group answers for every group. Declared, not read from the command text: a script the command names
    can read GROUP unseen. With no ZONE_CHECK_CMD the check is `make check`, which can read GROUP; a target replaces
    ZONE_CHECK_CMD with cargo check. Either way groups stay apart."""
    return (target is None and os.environ.get("ZONE_CHECK_GROUP_BLIND") == "1"
            and bool(os.environ.get("ZONE_CHECK_CMD")))
