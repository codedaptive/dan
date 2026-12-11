from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in land_v55/session/__init__.py before this file runs


def move_branch(repo, branch, new, old):
    """Advance `branch` from `old` to `new` (new must descend from old)."""
    co = host.checkout_of(repo, branch)
    if co:
        r = host.git(co, "merge", "--ff-only", "-q", new, check=False)
        if r.returncode:
            host.sys.exit(f"{branch} is checked out at {co} and could not fast-forward:\n"
                     f"{r.stderr.strip()}\nNothing was changed.")
    else:
        host.git(repo, "update-ref", f"refs/heads/{branch}", new, old)
