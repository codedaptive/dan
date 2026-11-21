from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in land_v55/session/__init__.py before this file runs


def originals(repo, rng):
    revs = rng if isinstance(rng, (list, tuple)) else [rng]
    return host.out(repo, "log", "--reverse", "--format=%s", *revs)
