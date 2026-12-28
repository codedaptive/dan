from __future__ import annotations

import re

from dan.landing.approval.records import approval_record
from dan.landing.records.record_result import record_result
from dan.landing.records.result_at import result_at
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team


def unkept_approval(ports: LandingPorts, team: Team, zone: str, change_id: str, commit: str | None) -> str | None:
    """Why the zone's approval is not passed to the move of its squash out (change_id, whose commit squash_commit
    resolved to commit, None when it found no single one), for move_zones_onto to print after "approval not
    re-recorded: "; None when the zone has no approval record (approval_record) or the record stands for commit (it
    names commit). The approval keeps forward only and to the same own patch (standing_approval), so a commit made
    before it, one whose order against it cannot be read, and one whose own patch differs are named here."""
    record = approval_record(ports, team, zone, commit)
    if record is None:
        return None
    if commit is None:
        return f"squash_commit found no single commit for {change_id}"
    if record.get("commit_id") == commit:
        return None
    match ports.made_after_approval(team, record, commit):
        case False:
            order = f"{commit} was made before it"
        case None:
            order = f"the order of {commit} against it cannot be read"
        case _:
            order = f"{commit}'s own patch differs from the approved commit's"
    return f"standing_approval found none for {commit} (the approval names {record.get('commit_id')}; {order})"


def kept_approval(ports: LandingPorts, team: Team, zone: str, approved: str, current: str) -> tuple[str, str] | None:
    """Whether the approval of the zone's squash out at approved still holds at its commit current, as (how, since)
    for the re-record: ("re-record", approved) when current's own patch is approved's (ccwuji rereview's same_patch,
    unchanged_since, SPEC v5.5 §7 step 4); ("re-record-fix", approved) when the approval (approval_record, with approved for an old-form record) records
    Kong's fix and `git diff` from approved, the commit the approval names (the one Kong reviewed, or the one a
    re-record moved it to), to current (fix_diff) is that fix, compared without index lines and hunk-header line
    numbers (without_positions) and the rest byte for byte, so a save to the fix folder after the approval voids it;
    else None."""
    if ports.workflow.unchanged_since(team.repo, current, approved):
        return "re-record", approved
    fix = (approval_record(ports, team, zone, approved) or {}).get("fix")
    if not (isinstance(fix, str) and fix):
        return None
    if without_positions(ports.workflow.fix_diff(team.repo, approved, current)) != without_positions(fix):
        return None
    return "re-record-fix", approved


_HUNK_HEADER = re.compile(r"^@@ -\d+(?:,\d+)? \+\d+(?:,\d+)? @@")


def without_positions(diff: str) -> str:
    """The diff without its `index ` lines and with each hunk header's line numbers dropped (leaving `@@ @@` and the
    section text after it), split on "\\n" only, as git ends diff lines: a patch moved onto another parent keeps its
    text, not its blobs or line numbers."""
    return "\n".join(
        _HUNK_HEADER.sub("@@ @@", line, count=1) for line in diff.split("\n") if not line.startswith("index ")
    )


def save_kept_approval(
    ports: LandingPorts,
    team: Team,
    zone: str,
    change_id: str,
    current: str,
    kept: tuple[str, str],
    approved: str,
    *,
    moved: bool = False,
    result: bool = True,
) -> None:
    """Re-record the approval of the zone's squash out at current that kept_approval kept as (how, since): save it with
    how and the approved commit, then print the re-record line, which names the squash by change_id, marked moved for
    a zone move's squash."""
    how, since = kept
    prior = result_at(ports, team, zone, "approval", approved) if result else None
    ports.save_approval(team, zone, current, how, approved)
    if result:
        record_result(
            ports, team, "approval", "pass", current, zone, "codeteam-land",
            [f"land/approvals/{current}.json"], prior and prior["id"],
        )
    ports.output(
        f"re-recorded {change_id} {current} ({'moved, ' if moved else ''}"
        f"{'no change' if how == 're-record' else 'only the recorded fix'} since {since})"
    )
