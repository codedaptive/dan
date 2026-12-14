"""own_diff_hash: the fingerprint of a request folder's own diff, which a passing tool-check row carries across a
rebase that leaves it byte-identical."""
from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def own_diff_hash(team: Team, top: Path, base: str, paths: list[str] | None = None) -> str:
    """The sha256 hex digest of `git diff --no-ext-diff --no-color <base> HEAD` run in top, every line starting
    "index " removed (its blob ids change when a rebase changes a file around the request's lines). The pathspec is
    the whole folder ("."), except when paths (the request's paths) are given and HEAD's history above base holds a
    merge: a partner request's folder sits on a merge with the partner zones' sides, so the pathspec is its paths
    plus every file its own commits touch (the non-merge commits above base that no partner side, a merge's second
    or later parent, reaches; below or above the merge), which keeps the partner's other files out of the
    fingerprint and the request's own lines past its paths in. A linear folder's whole diff is its own. On a team
    that runs ccjin (runs_ccjin) the pathspec also leaves out validation/jin/, the receipts that ride the commits.
    Raises RuntimeError when git fails (git_stdout)."""
    diff = host.git_stdout(top, "diff", "--no-ext-diff", "--no-color", base, "HEAD", "--",
                           *host.own_commit_files(team, top, base, paths))
    kept = "\n".join(line for line in diff.splitlines() if not line.startswith("index "))
    return host.hashlib.sha256(kept.encode()).hexdigest()
