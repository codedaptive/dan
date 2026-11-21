from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in land_v55/session/__init__.py before this file runs


def read_picks(t, path):
    """The commits a --picks file names, one per line (the first word; # starts a
    comment), resolved to full ids."""
    try:
        words = [ln.split("#", 1)[0].split() for ln in host.Path(path).read_text().splitlines()]
    except OSError as e:
        host.sys.exit(f"--picks: {e}")
    picks = []
    for w in words:
        if not w:
            continue
        r = host.git(t.repo, "rev-parse", "--verify", "-q", f"{w[0]}^{{commit}}", check=False)
        if r.returncode:
            host.sys.exit(f"--picks: {w[0]} is not a commit")
        c = r.stdout.strip()
        if c not in picks:
            picks.append(c)
    if not picks:
        host.sys.exit(f"--picks: {path} names no commits")
    return picks
