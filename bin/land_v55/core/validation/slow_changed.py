# slow_changed: runs in bin/codeteam-land's namespace, loaded by land_v55/core.
def slow_changed(team, prev, h):
    if not prev:
        return None
    r = git(team.repo, "diff", "--name-only", prev, h, check=False)
    return set(r.stdout.split()) if r.returncode == 0 else None
