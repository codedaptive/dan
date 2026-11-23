"""generated_write: whether a write outside the walls is a generated file this v5.5 request may carry (SPEC v5.5 §18).

A request that changes a generated file's input regenerates that file in the same request, wherever it lies, so the
guard lets the write through. Which files cross is codeteam_generated_crossing's answer, which land's G1 is to give too;
this module only gathers its inputs: the paths the request changed itself (own_changes, which leaves out what a merge
with a partner brought in) plus the path being written.
Named limit (Orc #10156, Orc #10531), the record keeps no zone commit from the moment of a rebase (`base` is the
cut-time one), so after its join a request counts as its own:
(a) same-zone sibling commits that a rebase slid under it, a landing-set member's included: bin/land_v55/set_join.py:32
    rebases it, and set_join.py:49 replaces merge_parents[0] with its own last commit on the join;
(b) what a rebase of the zone onto a new origin (SPEC v5.5 §9 step 3) brings under a joined folder that is still open,
    because `base` is then stale.
"""
from pathlib import Path

import zone_guard.config  # noqa: F401  (before codeteam_generated_crossing: it puts share/ on sys.path)
from codeteam_generated_crossing import generated_crossing
from codeteam_generated_key import generated_key
from request_root import request_root
from zone_guard.config import LANE, TEAM_ROOT
from zone_guard.lane_rule import lane_rule
from zone_guard.manifest import manifest
from zone_guard.own_changes import own_changes
from zone_guard.repo_rel import repo_rel


def _crosses(p: str) -> bool:
    if not (TEAM_ROOT and LANE):
        return False
    root = request_root(p, str(TEAM_ROOT), LANE)
    if root is None or not (root / ".jj").is_dir():
        return False
    key = generated_key(manifest())
    if not key:   # nothing in this team crosses: no need to run jj
        return False
    rel = repo_rel(p)
    # jj's names are relative to the request root; a nested .git below it would make repo_rel answer for another root.
    changed = own_changes(root) if rel and Path(p) == root / rel else None
    if changed is None:
        return False
    walls = lane_rule()
    # The helper allows an orchestrator-owned generated file (refused_by names the orchestrator first, not the
    # lane's walls), and such a file stays the orchestrator's to write.
    return rel in generated_crossing(changed + [rel], walls, key)[0] and not walls.orchestrator_owned(rel)


def generated_write(p: str) -> bool:
    """True when p (resolved, and outside this lane's walls by classify) is in one of this lane's v5.5 request
    folders whose record is good, and the paths the request changed itself, with p, make p a generated file that
    crosses."""
    try:
        return _crosses(p)
    except Exception:   # the guard lets a command through on its own exceptions; here one must refuse
        return False
