from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in land_v55/session/__init__.py before this file runs


def carried_trailers(repo, rng):
    """The git trailers of the commits in rng, in order, without duplicates (same key and value), less
    the ones codeteam writes on a squash. A squash keeps them, so a lane's reasons (push-checks'
    Interface-unchanged, Port-tests, Removal-minor) reach the commit Kong reviews (PC1, K-751)."""
    revs = rng if isinstance(rng, (list, tuple)) else [rng]
    raw = host.git(repo, "log", "--reverse", "-z", "--format=%(trailers:unfold,only)", *revs, check=False).stdout
    seen, lines = set(), []
    for block in raw.split("\0"):
        for line in block.splitlines():
            key, sep, val = line.partition(":")
            key, val = key.strip(), val.strip()
            if not sep or not key or not val or " " in key or key.lower() in host.OWN_TRAILERS:
                continue
            if (key.lower(), val) not in seen:
                seen.add((key.lower(), val))
                lines.append(f"{key}: {val}")
    return lines
