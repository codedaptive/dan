from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in land_v55/session/__init__.py before this file runs


def ensure_branch(t, team, name, start):
    if host.branch_exists(t.repo, name):
        if host.git(t.repo, "merge-base", "--is-ancestor", start, name, check=False).returncode:
            host.warn(f"branch {name} does not descend from {start}")
        host.say_line(f"branch {name}: kept")
        return
    host.git(t.repo, "branch", name, start)
    host.remember(team, "created_branches", {"name": name, "repo": str(t.repo)})
    host.guard_push(t, name)
    host.say_line(f"branch {name}: created from {start}")
