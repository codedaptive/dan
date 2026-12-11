# clear_stale_branch: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def clear_stale_branch(team, branch: str, wo: str, path: Path) -> None:
    """A branch a cut left with no record and no tree (a checkout that died: moot #3887, 2026-11-11, the disk was
    full) holds nothing beyond integration: it is kept as refs/archive/wo/<wo> and removed, so the cut can go on.
    One with commits of its own, or with a tree, is refused by name."""
    tip = git(team.repo, "rev-parse", "-q", "--verify", f"refs/heads/{branch}", check=False).stdout.strip()
    if not tip:
        return
    on_integration = git(team.repo, "merge-base", "--is-ancestor", tip, team.integration, check=False).returncode == 0
    if path.exists() or not on_integration:
        die(f"branch {branch} exists with {'a tree at ' + str(path) if path.exists() else 'commits of its own'} and no "
            f"work order record; retire or rename it first (codeteam-land {team.manifest} wo-retire {wo}).")
    git(team.repo, "update-ref", f"refs/archive/wo/{wo}", tip)
    git(team.repo, "worktree", "prune", check=False)
    git(team.repo, "branch", "-D", branch)
    print(f"{wo}: an earlier cut left branch {branch} with nothing of its own; it is kept as refs/archive/wo/{wo} "
          "and cut again", file=sys.stderr)
