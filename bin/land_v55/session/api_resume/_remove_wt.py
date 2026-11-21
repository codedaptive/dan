from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in land_v55/session/__init__.py before this file runs


def _remove_wt(t, rp, why, dry_run, drop_branch=False, branch="") -> int:
    """drop_branch: work that will never be accepted (failed attempts, gauntlet losers):
    the worktree goes even with uncommitted files, and so does its branch."""
    if dry_run:
        host.say_line(f"  would remove {host.Path(rp).name} ({why}{'; with branch' if drop_branch else ''})")
        return 1
    for d in host._build_dirs(host.Path(rp)):
        host.shutil.rmtree(d, ignore_errors=True)
    cmd = ["git", "-C", str(t.repo), "worktree", "remove", *(["--force", "--force"] if drop_branch else []), rp]
    r = host.subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode == 0:
        if drop_branch and branch:
            host.subprocess.run(["git", "-C", str(t.repo), "branch", "-D", branch], capture_output=True)
        host.say_line(f"  removed {host.Path(rp).name} ({why}; {'branch deleted' if drop_branch else 'branch kept'})")
        return 1
    host.say_line(f"  left {host.Path(rp).name}: {r.stderr.strip()[:120]}")
    return 0
