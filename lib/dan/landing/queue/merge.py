import sys
from pathlib import Path

from dan.landing.queue.changes import work_order_files
from dan.landing.queue.steps import test_units
from dan.landing.reach.paths import touches_zone
from dan.landing.shared.commands import CONFLICT, git, out
from dan.manifest.landing import jin2
from dan.ports.landing import LandingPorts
from dan.testsel.kinds import kinds_by_name


def merge_failure(tree: str | Path, result, *, ports: LandingPorts) -> str:
    """Why a merge in a work order tree failed: its conflicted files, or, when there are none (git refused to start,
    say over a local change), git's own words. tessera #3945: an empty 'conflicts in:' list named nothing."""
    files = out(ports, tree, "diff", "--name-only", "--diff-filter=U")
    if files:
        return f"conflicts in:\n{files}"
    said = "\n".join(f"  {line}" for line in f"{result.stderr or ''}\n{result.stdout or ''}".strip().splitlines()[-12:])
    return f"failed with no conflicted file; git said:\n{said or '  nothing'}"


def merge_checked_base(team, rec: dict, base: str, only_docs: str | bool | None, test: bool=True, *, ports: LandingPorts) -> None:
    before = out(ports, rec["tree"], "rev-parse", "HEAD")
    merged = git(ports, rec["tree"], "merge", "--no-edit", base, check=False)
    if merged.returncode:
        print(f"{rec['wo']}: merging {team.integration} {merge_failure(rec['tree'], merged, ports=ports)}\n"
              "Resolve it and commit, then run land again.")
        sys.exit(CONFLICT)
    if not jin2(team.m) and test and not only_docs and not kinds_by_name(getattr(team, "m", {}).get("env", {})):
        docs = tuple(team.c("docs_only_suffixes", [".md"]))
        merged = [f for f in out(ports, rec["tree"], "diff", "--name-only", before, "HEAD").splitlines()
                  if f and not f.endswith(docs)]
        if touches_zone(team.zones, merged, rec["zone"]):
            test_units(team, rec, files=work_order_files(team, rec, ports=ports), ports=ports)
