from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def commit_on_base(team: Team, commit: str, what: str) -> bool:
    """Whether commit is on the team's base branch (git merge-base --is-ancestor against refs/heads/<base>, base from
    the manifest, main by default): exit 0 is True and 1 is False. Any other exit is a read that cannot answer, so it
    is refused (host.die, exit 1) as `<what>: cannot tell whether <commit> is on <base>: ...` with git's first stderr
    line, never taken as either answer. It takes no lock: callers hold the approvals lock around it, and that flock is
    not re-entrant."""
    base = team.m.get("base", "main")
    r = host.git(team.repo, "merge-base", "--is-ancestor", commit, f"refs/heads/{base}", check=False)
    if r.returncode in (0, 1):
        return r.returncode == 0
    detail = r.stderr.strip().splitlines()
    host.die(f"{what}: cannot tell whether {commit} is on {base}: git merge-base exited {r.returncode}"
             + (f": {detail[0]}" if detail else ""), 1)
