from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in land_v55/session/__init__.py before this file runs


def drop_request_branches(t, ids, why, dry_run) -> int:
    """Delete the branches of a request's recorded worktrees, here and on GitHub: superseded leads and
    failed attempts of a request that has landed, or of a feature that is approved (R-193; WB1, Bob
    2026-10-28). A branch still checked out in a worktree is left for that worktree's own sweep. A GitHub
    copy goes only when this repo holds its commit: unseen work is never deleted."""
    repo = str(t.repo)
    checked_out = {l.split(" ", 1)[1].replace("refs/heads/", "")
                   for l in host.git(t.repo, "worktree", "list", "--porcelain", check=False).stdout.splitlines()
                   if l.startswith("branch ")}
    remote = host._remote_heads(t)
    n = 0
    for w in ids:
        b = host._request_branch(w)
        if b in checked_out:
            continue
        here = host.git(t.repo, "rev-parse", "-q", "--verify", f"refs/heads/{b}", check=False).returncode == 0
        there = b in remote and host.git(t.repo, "cat-file", "-e", f"{remote[b]}^{{commit}}", check=False).returncode == 0
        if not (here or there):
            continue
        where = " and ".join(x for x, on in (("here", here), ("GitHub", there)) if on)
        if dry_run:
            host.say_line(f"  would delete {b} ({where}; {why})"); n += 1; continue
        if here:
            host.git(t.repo, "branch", "-D", b, check=False)
        if there:
            if host.git(t.repo, "push", "-q", "origin", "--delete", b, check=False).returncode == 0:
                remote.pop(b, None)
        host.say_line(f"  deleted {b} ({where}; {why})"); n += 1
    return n
