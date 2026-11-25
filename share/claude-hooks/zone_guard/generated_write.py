"""generated_write: whether a write outside the walls is a generated file this v5.5 request may carry (SPEC v5.5 §18).

A request that changes a generated file's input regenerates that file in the same request, wherever it lies, so the
guard lets the write through. Which files cross is codeteam_generated_crossing's answer, which land's G1 is to give too;
this module only gathers its inputs: the paths the request changed itself plus the path being written.
The team's manifest picks how the request folder is recognised and how its changes are read (history_mr):
- jj, the default: a folder with a .jj folder, read by own_changes, which leaves out what a merge with a partner
  brought in. After a join its own commits start at the record's zone_boundary, the zone commit land re-records at
  each join, so same-zone commits a rebase slid under it do not count.
- mr (`[land] history = "mr"`): a Mortar request folder of this lane (mortar_request), read with git by git_changes:
  the request's changes since its merge-base with the zone branch. Mortar's join rebases the request onto the zone, so
  the zone's commits normally stay below the base; landing sets, and so partners, are unused by mr teams until G6/G7;
  a merge commit between the base and HEAD refuses, but a partner's commits copied in by rebase or cherry-pick are
  non-merge commits in base..HEAD and count as the request's own, as under the jj read.
  When the folder's Mortar record carries a `base`, the base is never below the request's merge-base with it; a
  `base` that names no commit refuses. Named limits of the mr read, beside jj's: the base follows the live ref
  refs/heads/zone/<lane>, so (c) for a record without `base`, a zone rewritten onto a new origin under an open
  folder leaves old same-zone commits under the merge-base and they count, as in (b) below (with one, the base is
  never below `base`'s merge-base, so old commits under it stay out, or the two bases are not in line and it
  refuses); (d) for a record without `base`, a zone branch moved back where the guard does not look (reset or rebase
  while HEAD is zone/<lane>, a script; a lane session is refused update-ref, branch -f and the like on a zone ref:
  zone_ref_move names its limits) moves the base back, and the zone's later changes count as own.
Named limits of the jj read (Orc #10156, Orc #10531), each with when it applies. After its join a request counts as
its own:
(a) for a record without zone_boundary (it keeps no zone commit from the moment of a rebase; `base` is the cut-time
    one), same-zone sibling commits that a rebase slid under it, a landing-set member's included:
    bin/land_v55/set_join.py:34-35 rebases it, and set_join.py:51 replaces merge_parents[0] with its own last commit on
    the join;
(b) with or without zone_boundary, what a rebase of the zone onto a new origin (SPEC v5.5 §9 step 3) brings under a
    joined folder that is still open, because `base`, or the recorded zone_boundary until the next join, is then
    stale;
and before a join:
(e) the base is the live zone bookmark, so a move back by jj undo, op restore or op revert (a lane
    session is refused a bookmark move back: zone_bookmark_move) counts the zone's later changes as own.
"""
import tomllib
from pathlib import Path

import zone_guard.config  # noqa: F401  (before codeteam_generated_crossing: it puts share/ on sys.path)
from codeteam_generated_crossing import generated_crossing
from codeteam_generated_key import generated_key
from request_root import request_root
from zone_guard.config import LANE, TEAM_ROOT
from zone_guard.git_changes import git_changes
from zone_guard.history_mr import history_mr
from zone_guard.lane_rule import lane_rule
from zone_guard.manifest import manifest
from zone_guard.mortar_request import mortar_request
from zone_guard.own_changes import own_changes
from zone_guard.repo_rel import repo_rel


def _crosses(p: str) -> bool:
    if not (TEAM_ROOT and LANE):
        return False
    root = request_root(p, str(TEAM_ROOT), LANE)
    if root is None:
        return False
    # Parsed once for both readers; a manifest that cannot be read raises, and generated_write refuses.
    with open(manifest(), "rb") as f:
        team = tomllib.load(f)
    key = generated_key(team)
    if not key:   # nothing in this team crosses: no need to run jj or git
        return False
    mr = history_mr(team)
    if not (mortar_request(root) if mr else (root / ".jj").is_dir()):
        return False
    rel = repo_rel(p)
    # Both reads name paths relative to the request root; a nested .git below it would make repo_rel answer for
    # another root.
    changed = (git_changes if mr else own_changes)(root) if rel and Path(p) == root / rel else None
    if changed is None:
        return False
    walls = lane_rule()
    # The helper allows an orchestrator-owned generated file (refused_by names the orchestrator first, not the
    # lane's walls), and such a file stays the orchestrator's to write.
    return rel in generated_crossing(changed + [rel], walls, key)[0] and not walls.orchestrator_owned(rel)


def generated_write(p: str) -> bool:
    """True when p (resolved, and outside this lane's walls by classify) is in one of this lane's request folders (a
    v5.5 folder with .jj; for an mr team, a Mortar request folder) whose record is good, and
    the paths the request changed itself, with p, make p a generated file that crosses."""
    try:
        return _crosses(p)
    except Exception:   # the guard lets a command through on most of its own exceptions; here any one must refuse
        return False
