from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in land_v55/session/__init__.py before this file runs


def _git_env() -> dict:
    """LIFTED (wormhole/validation.py): environment for git subprocesses,
    with git-lfs reachable.

    mootx01-ee configures LFS hooks. The wormhole is launched from a shell
    whose PATH lacks /opt/homebrew/bin, so post-checkout and post-commit
    error on every replayed commit and the operation fails -- reported
    generically as "conflicts". That sent three approved tasks round the
    revalidation loop repeatedly.

    Of /opt/homebrew/bin and /usr/local/bin, those that are directories and
    are not on PATH are missing. With /opt/homebrew/bin already on PATH, the
    missing ones go right after its first occurrence; otherwise they are
    prepended as one block in that order, so Homebrew comes first (R-7;
    S-14's Homebrew order). A directory already on PATH never moves, and
    nothing is added twice.
    """
    env = dict(host.os.environ)
    parts = env.get("PATH", "").split(":")
    missing = [d for d in ("/opt/homebrew/bin", "/usr/local/bin")
               if host.Path(d).is_dir() and d not in parts]
    if not missing:
        return env
    if "/opt/homebrew/bin" in parts:
        at = parts.index("/opt/homebrew/bin") + 1
        env["PATH"] = ":".join(parts[:at] + missing + parts[at:])
    else:
        env["PATH"] = ":".join(missing) + ":" + env.get("PATH", "")
    return env
