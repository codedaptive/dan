from __future__ import annotations

import re

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs

_HUNK_HEADER = re.compile(r"^@@ -\d+(?:,\d+)? \+\d+(?:,\d+)? @@")


def _without_positions(diff: str) -> str:
    """The diff without its `index ` lines and with each hunk header's line numbers dropped (leaving
    `@@ @@` and the section text after it): the fix re-diffed after a rebase moves its blobs and lines, not its text.
    It splits on "\\n" only, as git ends diff lines, so a carriage return or form feed inside a content line never
    starts a line of its own."""
    return "\n".join(
        _HUNK_HEADER.sub("@@ @@", line, count=1)
        for line in diff.split("\n")
        if not line.startswith("index ")
    )


def kept_approval(team: Team, zone: str, approved: str, current: str) -> tuple[str, str] | None:
    """Whether the approval of the zone's squash out at approved still holds at its commit current, as (how, since)
    for the re-record: ("re-record", approved) when the diff is unchanged since (settled S-3); ("re-record-fix",
    approved) when the approval (approval_record, with approved for an old-form record) records Kong's fix and
    `git diff` from approved, the commit the approval names (the one Kong reviewed, or the one a re-record moved it
    to), to current (fix_diff) is that fix, compared without index lines and hunk-header line numbers and the rest
    byte for byte, so a save to the fix folder after the approval voids it; else None."""
    if host.codeteam_jj.unchanged_since(team.repo, current, approved):
        return "re-record", approved
    fix = (host.approval_record(team, zone, approved) or {}).get("fix")
    if not (isinstance(fix, str) and fix):
        return None
    if _without_positions(host.codeteam_jj.fix_diff(team.repo, approved, current)) != _without_positions(fix):
        return None
    return "re-record-fix", approved
