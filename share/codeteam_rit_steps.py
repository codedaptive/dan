import shlex
from collections.abc import Callable

from codeteam_find_tool import find_tool
from codeteam_rit_command import rit_command


def rit_steps(team, tree, zone: str, selector: str, files: list[str], *, zone_tests: Callable, test_folders: Callable,
              rit_roots: Callable, lane_rec: Callable, lane_test_key: Callable, zone_tool: str,
              test_template: str) -> list[tuple[str, str]]:
    ids = lane_rec(team, zone).get("jin_checks", {}).get("integration")
    if ids:
        ccjin = find_tool("ccjin")[0]
        return [(f"rits {zone} (ccjin)", " ".join(shlex.quote(w) for w in (ccjin or "ccjin", "run", *ids)))]
    template = rit_command(team.c("test", test_template), selector, team.c("rit_test", None))
    if template is None:
        return zone_tests(team, tree, zone, "land", group="integration", files=files)
    return [(f"rits {zone} ({d})", template.replace("{dir}", shlex.quote(d)).replace("{zone}", shlex.quote(zone))
             .replace("{cls}", "land"))
            for d in rit_roots(tree, test_folders(team, tree, zone, "integration", files), selector)]
