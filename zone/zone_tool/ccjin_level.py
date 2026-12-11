"""The ccjin level a D281 group's run of one target resolves to, with its selector words and status (ccjin_level)."""
from collections.abc import Mapping
from pathlib import Path
from typing import Callable

from zone_tool.ccjin_exit import NO_CHECKS, NO_VERDICT
from zone_tool.ccjin_selector import ccjin_selector
from zone_tool.nameless_lane import nameless_lane


def ccjin_level(environ: Mapping[str, str], root: Path, target: str, group: str,
                call: Callable[[Path, list[str]], dict]) -> tuple[str, list[str], dict] | int:
    """(level, words, status) for target's run of group, asking ccjin through call(root, words): the level, the
    selector words (ccjin_selector) and ccjin's answer to `status --level <level> <words>`. Or the rc of a run that
    selects nothing: NO_VERDICT for a nameless lane at its zone or the repo root (nameless_lane), NO_CHECKS for an
    owns lane at its zone or the root that lists no id at the level. A folder zone that declares no own check at the
    level (ccjin_selector's []) is asked of nobody, since `status` with no words selects every check: its status is
    an empty checks list.

    SPEC-tatertot-stage5 section 1, "The level a test group runs": unit is level unit and validation level
    validation; any other group but integration is passed to ccjin as it is. integration runs level zone (the ZITs)
    when the target selects a check there, else level integration (the RITs), never both: an owns lane at its zone or
    the root by its jin_checks.zone ids, else its jin_checks.integration ids; a folder zone by its own zone checks,
    else its own integration checks (folder_zone_checks); any other target by `status --level zone <target>`, and
    when that answers an empty checks list with no problems, `status --level integration <target>`. A target that
    selects neither answers an empty checks list, which the caller reads as no check."""
    level = "zone" if group == "integration" else group
    words = ccjin_selector(environ, root, target, level)
    if group == "integration" and (words == [] or words is None and not nameless_lane(environ)):
        level, words = "integration", ccjin_selector(environ, root, target, "integration")
    if words is None:
        return NO_VERDICT if nameless_lane(environ) else NO_CHECKS
    if not words:
        return level, words, {"checks": []}
    status = call(root, ["status", "--level", level, *words])
    if group == "integration" and level == "zone" and words == [target] and status.get("checks") == [] and not status.get("problems"):
        level, status = "integration", call(root, ["status", "--level", "integration", *words])
    return level, words, status
