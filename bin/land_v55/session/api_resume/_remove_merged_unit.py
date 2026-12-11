from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in land_v55/session/__init__.py before this file runs


def _remove_merged_unit(t: Team, team, path: Path, rp: str, lane, branch: str, locked: bool, units: bool, cutoff: float, dry_run: bool) -> bool:
    """Remove a unit worktree that _merged_idle_unit picks (merged into its lane's standing worktree, no tracked
    changes, idle since cutoff) with its branch, or say it would on a dry run. False when the tree is not such a unit;
    the caller then clears its idle build output, a zone tree's only while its ZIT lock is free. True otherwise, so the
    caller moves on: after the dry-run line, or after clearing the unit's build output and asking git to remove it,
    even when git refuses (the unit then stays, its build output cleared as far as rmtree could clear it, and nothing is
    said)."""
    if not host._merged_idle_unit(t, team, path, rp, lane, branch, locked, units, cutoff):
        return False
    if dry_run:
        host.say_line(f"{lane}: would remove merged unit worktree {path.name}")
        return True
    for d in host._build_dirs(path):
        host.shutil.rmtree(d, ignore_errors=True)
    r = host.subprocess.run(["git", "-C", str(t.repo), "worktree", "remove", "--force", rp],
                            capture_output=True, text=True)
    if r.returncode == 0:
        host.subprocess.run(["git", "-C", str(t.repo), "branch", "-D", branch], capture_output=True)
        host.say_line(f"{lane}: removed merged unit worktree {path.name}")
    return True
