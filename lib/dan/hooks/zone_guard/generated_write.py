"""generated_write: whether a write outside the walls is a generated file this v5.5 request may carry (SPEC v5.5 §18).

A request that changes a generated file's input regenerates that file in the same request, wherever it lies, so the
guard lets the write through. Which files cross is dan.paths.walls.generated_crossing's answer, which land's G1 is to give too;
this module only gathers its inputs: the paths the request changed itself plus the path being written.
The request folder is a Wuji request folder of this lane (wuji_request), read with git by git_changes: the request's
changes since its merge-base with the zone branch. Wuji's join rebases the request onto the zone, so the zone's commits
normally stay below the base. The read is the request's working tree against its base (committed and uncommitted
tracked changes) plus its untracked files, as git_changes reads it, and reads no landing set (SPEC v5.5 §17) or
partner; a merge commit between the base and HEAD refuses, but a partner's commits copied in by rebase or
cherry-pick are non-merge commits in base..HEAD and count as the request's own.
When the folder's Wuji record carries a `base`, the base is never below the request's merge-base with it; a `base`
that names no commit refuses, and so does a record that cannot be read (wuji_request is False on a WujiFault).
Named limits of this read: the base follows the live ref refs/heads/zone/<lane>, so
(a) for a record without `base`, a zone rewritten onto a new origin (SPEC v5.5 §9 step 3) under an open folder leaves
old same-zone commits under the merge-base and they count (with one, the base is never below `base`'s merge-base, so
old commits under it stay out, or the two bases are not in line and it refuses); (b) for a record without `base`, a
zone branch moved back where the guard does not look (reset or rebase while HEAD is zone/<lane>, a script; a lane
session is refused update-ref, branch -f and the like on a zone ref: zone_ref_move names its limits) moves the base
back, and the zone's later changes count as own.
"""
from pathlib import Path

from dan.hooks.zone_guard.request_root import request_root

from dan.hooks.zone_guard.git_changes import git_changes
from dan.hooks.zone_guard.lane_rule import lane_rule
from dan.hooks.zone_guard.repo_rel import repo_rel
from dan.hooks.zone_guard.manifest_table import cached_manifest
from dan.hooks.zone_guard.wuji_request import wuji_request


def _crosses(ctx, p: str) -> bool:
    if not (ctx.TEAM_ROOT and ctx.LANE):
        return False
    root = request_root(ctx, p, str(ctx.TEAM_ROOT), ctx.LANE)
    if root is None:
        return False
    # A manifest that cannot be read is {}, which has no generated key, so this refuses.
    key = ctx.ports.generated_key(cached_manifest(ctx))
    if not key:   # nothing in this team crosses, or the manifest is unreadable: no need to run git
        return False
    if not wuji_request(ctx, root):
        return False
    rel = repo_rel(ctx, p)
    # git_changes names paths relative to the request root; a nested .git below it would make repo_rel answer for
    # another root.
    changed = git_changes(ctx, root) if rel and Path(p) == root / rel else None
    if changed is None:
        return False
    return rel in ctx.ports.generated_crossing(changed + [rel], lane_rule(ctx), key)[0]


def generated_write(ctx, p: str) -> bool:
    """True when p (resolved, and outside this lane's walls by classify) is in one of this lane's request folders (a
    Wuji request folder) whose record is good, and the paths the request changed itself, with p, make p a generated
    file that crosses."""
    try:
        return _crosses(ctx, p)
    except Exception:   # the guard lets a command through on most of its own exceptions; here any one must refuse
        return False
