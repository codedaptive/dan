"""generated_write: whether a write outside the walls is a generated file this v5.5 request may carry (SPEC v5.5 §18).

A request that changes a generated file's input regenerates that file in the same request, wherever it lies, so the
guard lets the write through. Which files cross is codeteam_generated_crossing's answer, which land's G1 is to give too;
this module only gathers its inputs: the request's changed paths (jj diff against the zone bookmark, which snapshots
the working copy first, so an input edited and not yet committed counts) plus the path being written.
"""
import subprocess
from pathlib import Path

import zone_guard.config  # noqa: F401  (before codeteam_generated_crossing: it puts share/ on sys.path)
from codeteam_generated_crossing import generated_crossing
from codeteam_generated_key import generated_key
from read_request_record import read_request_record
from request_root import request_root
from zone_guard.config import LANE, TEAM_ROOT
from zone_guard.lane_rule import lane_rule
from zone_guard.manifest import manifest
from zone_guard.repo_rel import repo_rel

_JJ_SECONDS = 10   # a pretool hook holds the agent's tool call while jj runs, so jj gets a bound


def _changed(root: Path) -> list[str] | None:
    """The repo-relative paths request folder root changed since its zone bookmark, or None when its record is bad
    or jj diff exits non-zero. A jj that cannot start or runs past the timeout raises, and generated_write refuses."""
    bookmark, problem = read_request_record(TEAM_ROOT / "land" / "wo" / f"{root.name}.json", root)
    if problem:
        return None
    # jj prints names relative to its cwd, not to -R, so it runs in the folder to print repo-relative names.
    # The timeout bounds a jj held on its lock; TimeoutExpired is an exception, so generated_write refuses.
    diff = subprocess.run(["jj", "diff", "-R", str(root), "-r", f"{bookmark}..@", "--name-only"],
                          capture_output=True, text=True, cwd=root, stdin=subprocess.DEVNULL, timeout=_JJ_SECONDS)
    if diff.returncode != 0:
        return None
    return [line for line in diff.stdout.splitlines() if line]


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
    changed = _changed(root) if rel and Path(p) == root / rel else None
    if changed is None:
        return False
    walls = lane_rule()
    # The helper allows an orchestrator-owned generated file (refused_by names the orchestrator first, not the
    # lane's walls), and such a file stays the orchestrator's to write.
    return rel in generated_crossing(changed + [rel], walls, key)[0] and not walls.orchestrator_owned(rel)


def generated_write(p: str) -> bool:
    """True when p (resolved, and outside this lane's walls by classify) is in one of this lane's v5.5 request
    folders whose record is good, and the request's changed paths, with p, make p a generated file that crosses."""
    try:
        return _crosses(p)
    except Exception:   # the guard lets a command through on its own exceptions; here one must refuse
        return False
