"""squash_paths: the repo paths a squash's net change touches, read from the history the team keeps.

The squash's message carries a document's Doc-Level line only while the squash still changes that document
(with_doc_levels), so a document changed by one member and restored by a later one states no level. The net diff
from origin to the zone's tip says that; a range of commits (jj -r origin..key) would list the document anyway.
"""
from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs

# Each changed file as its source and target path, NUL-ended: a rename names both sides, and no path is quoted.
_BOTH_SIDES = 'source.path() ++ "\\0" ++ target.path() ++ "\\0"'


def squash_paths(team: Team, folder: Path, origin: str, key: str, cfg: Path) -> set[str]:
    """The paths the diff from origin to key changes, both sides of a rename: under history "ccwuji" from git diff in
    the team repository (origin...key, renames split into a deletion and an addition), otherwise from jj diff in the
    zone folder."""
    if host.codeteam_jj.history() == "ccwuji":
        out = host.codeteam_jj._git(["diff", "--name-only", "-z", "--no-renames", f"{origin}...{key}"], team.repo,
                                    cfg, None).stdout
    else:
        out = host.codeteam_jj._jj(["--ignore-working-copy", "diff", "--from", origin, "--to", key, "-T", _BOTH_SIDES],
                                   folder, cfg, None).stdout
    return set(filter(None, out.split("\0")))
