from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in land_v55/session/__init__.py before this file runs


def backup(t, *branches):
    """Push each branch to origin as a backup. The base is never pushed here:
    the base is shipped by the session that owns shipping. Under [land] v55 every branch goes to
    refs/backup/<branch> on the remote, never refs/heads: origin's fetch refspec maps refs/heads/* only, so
    a fetch brings back no remote-tracking ref for a backup (S-23). Restore with
    `git fetch origin 'refs/backup/*:refs/heads/restored/*'`."""
    if not t.backup:
        return
    if host.git(t.repo, "remote", "get-url", "origin", check=False).returncode:
        return
    target = "refs/backup" if host.land_v55(t) else "refs/heads"
    for b in branches:
        if b == t.base:
            continue
        r = host.git(t.repo, "push", "-q", "--force", "origin", f"refs/heads/{b}:{target}/{b}", check=False)
        if r.returncode:
            host.warn(f"backup push of {b} failed: {r.stderr.strip()[-200:]}")
