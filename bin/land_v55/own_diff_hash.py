"""own_diff_hash: the fingerprint of a request folder's own diff, which a passing tool-check row carries across a
rebase that leaves it byte-identical."""
from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def own_diff_hash(team: Team, top: Path, base: str) -> str:
    """The sha256 hex digest of `git diff --no-ext-diff --no-color <base> HEAD` run in top, every line starting
    "index " removed (its blob ids change when a rebase changes a file around the request's lines); on a team that
    runs ccjin (runs_ccjin) the pathspec leaves out validation/jin/, the receipts that ride the commits. Raises
    RuntimeError when git fails (git_stdout)."""
    spec = ("--", ".", ":(exclude)validation/jin") if host.runs_ccjin(team) else ()
    diff = host.git_stdout(top, "diff", "--no-ext-diff", "--no-color", base, "HEAD", *spec)
    kept = "\n".join(line for line in diff.splitlines() if not line.startswith("index "))
    return host.hashlib.sha256(kept.encode()).hexdigest()
