import shlex
from collections.abc import Callable

from dan.manifest.landing import jin2
from dan.testsel.kinds import rit_command


def rit_steps(team, tree, zone: str, selector: str, files: list[str], *, find_tool: Callable, test_folders: Callable,
              rit_roots: Callable, lane_rec: Callable,
              test_template: str) -> list[tuple[str, str]]:
    if jin2(team.m):
        # One landing proof runs through the Jin port, never as a per-zone shell step.
        return []
    template = rit_command(team.c("test", test_template), selector, team.c("rit_test", None))
    if template is None:
        message = f"zone {zone} has no integration test command; its RITs cannot run"
        return [(f"rits {zone} (no integration checks)",
                 " ".join(shlex.quote(w) for w in ("sh", "-c", f"echo {shlex.quote(message)} >&2; exit 1")))]
    return [(f"rits {zone} ({d})", template.replace("{dir}", shlex.quote(d)).replace("{zone}", shlex.quote(zone))
             .replace("{cls}", "land"))
            for d in rit_roots(tree, test_folders(team, tree, zone, "integration", files), selector)]
