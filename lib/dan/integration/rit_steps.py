import shlex
from collections.abc import Callable

from dan.jin.argv import prove_words
from dan.manifest.landing import jin2
from dan.testsel.kinds import rit_command


def rit_steps(team, tree, zone: str, selector: str, files: list[str], *, find_tool: Callable, test_folders: Callable,
              rit_roots: Callable, lane_rec: Callable,
              test_template: str) -> list[tuple[str, str]]:
    if jin2(team.m):
        command = prove_words(find_tool("cjin")[0] or "cjin")
        return [(f"rits {zone} (cjin)", shlex.join(command))]
    ids = lane_rec(team, zone).get("jin_checks", {}).get("integration")
    if ids:
        ccjin = find_tool("ccjin")[0]
        return [(f"rits {zone} (ccjin)", " ".join(shlex.quote(w) for w in (ccjin or "ccjin", "run", *ids)))]
    template = rit_command(team.c("test", test_template), selector, team.c("rit_test", None))
    if template is None:
        message = f"zone {zone} has no jin_checks.integration registered; its RITs cannot run"
        return [(f"rits {zone} (no integration checks)",
                 " ".join(shlex.quote(w) for w in ("sh", "-c", f"echo {shlex.quote(message)} >&2; exit 1")))]
    return [(f"rits {zone} ({d})", template.replace("{dir}", shlex.quote(d)).replace("{zone}", shlex.quote(zone))
             .replace("{cls}", "land"))
            for d in rit_roots(tree, test_folders(team, tree, zone, "integration", files), selector)]
