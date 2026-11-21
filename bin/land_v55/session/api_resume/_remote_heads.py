from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in land_v55/session/__init__.py before this file runs


def _remote_heads(t):
    """origin's branches -> sha, read once per run; {} when backup is off or there is no origin."""
    key = str(t.repo)
    if key not in host._REMOTE_HEADS:
        heads = {}
        if t.backup and host.git(t.repo, "remote", "get-url", "origin", check=False).returncode == 0:
            r = host.git(t.repo, "ls-remote", "--heads", "origin", check=False)
            for l in r.stdout.splitlines():
                sha, ref = l.split()
                heads[ref.replace("refs/heads/", "")] = sha
        host._REMOTE_HEADS[key] = heads
    return host._REMOTE_HEADS[key]
