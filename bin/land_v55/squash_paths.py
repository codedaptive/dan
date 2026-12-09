"""squash_paths: the repo paths a squash's net change touches, read from the history the team keeps.

The squash's message carries a document's Doc-Level line only while the squash still changes that document
(with_doc_levels), so a document changed by one member and restored by a later one states no level. The net diff
from origin to the zone's tip says that; a range of commits (origin..key) would list the document anyway.
"""
from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def squash_paths(team: Team, origin: str, key: str, cfg: Path) -> set[str]:
    """The paths the diff from origin to key changes, both sides of a rename, from git diff in the team repository
    (origin...key, renames split into a deletion and an addition)."""
    out = host.codeteam_jj._git(["diff", "--name-only", "-z", "--no-renames", f"{origin}...{key}"], team.repo, cfg,
                                None).stdout
    return set(filter(None, out.split("\0")))
