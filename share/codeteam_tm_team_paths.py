"""team_paths: what a team keeps out of Time Machine, for codeteam_tm.team_paths."""
from __future__ import annotations

host: object  # a live view of share/codeteam_tm.py's namespace, set before this file runs by codeteam_jj_load_with_host on codeteam_tm's behalf


def team_paths(root: host.Path, repo: host.Path) -> list[host.Path]:
    """What a team keeps out of Time Machine: its land trees whole, and the build output of every other worktree of
    the repo under its root (work order, lane and lead trees). A worktree outside the root is another team's."""
    root = host.Path(root).resolve()
    land = root / "land"
    paths = [land / d for d in host.LAND_TREES if (land / d).is_dir()]
    try:
        r = host.subprocess.run(["git", "-C", str(repo), "worktree", "list", "--porcelain"], capture_output=True,
                                text=True, timeout=60)
        lines = r.stdout.splitlines() if r.returncode == 0 else []
    except (OSError, host.subprocess.SubprocessError):
        lines = []
    for line in lines:
        if not line.startswith("worktree "):
            continue
        tree = host.Path(line[len("worktree "):])
        try:
            rp = tree.resolve()
        except OSError:
            continue
        if not str(rp).startswith(str(root) + "/") or str(rp).startswith(str(land) + "/") or not rp.is_dir():
            continue
        paths.extend(host.build_dirs(tree))
    return paths
