from __future__ import annotations

import datetime as dt

import dan.landing.folders.coordinators as folders_coordinators
import dan.landing.moves.locks as moves_locks
from dan.landing.approval.records import approval_record
from dan.landing.approval.retention import kept_approval, save_kept_approval
from dan.landing.review.history import commit_times
from dan.landing.shared.commands import CONFLICT, GATE, die
from dan.model.errors import JjError
from dan.model.history import Landing
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team


def check_landing_approval(
    ports: LandingPorts, team: Team, change: str, change_id: str, zone: str, current: str
) -> None:
    """The zone's squash out needs an approval at its current commit (approval_record, with current for an old-form
    record). An approval recorded with a fix (approve --with-fix) is held with exit 3, nothing written, while the
    squash is unchanged since the reviewed commit: the fix is not folded in yet, and the message names the fold
    (`fold <zone> --fix <fix_request>`), or, for a record with no fix_request, asks for the approval again. An
    approval at another commit keeps forward only: a current commit made before the approval (made_after_approval
    False) is refused with exit 3 as older than it, since Kong's newer approval replaced its own, and one whose order
    against it cannot be read (None) is refused with exit 3 as unreadable; either way nothing is saved.
    Otherwise the approval is re-recorded when kept_approval keeps it (the own patch the approved one's, SPEC v5.5 §7
    step 4, or only Kong's recorded fix since the commit the approval names), and refused with exit 3 otherwise,
    with Kong asked (a REQUEST to the guard) to review only the added part: show <change_id> --since-approval;
    nothing is saved. The re-record runs
    under the approvals lock, after reading the approval again there: one a send-back or withdraw dropped since the
    first read (it no longer names the approved commit) is refused with exit 3 and nothing is saved, so a sent-back
    squash is never saved as approved (SPEC v5.5 §9). change and change_id only name the squash in the printed
    lines."""
    record = approval_record(ports, team, zone, current)
    if record is None:
        die(ports, f"land-change {change}: no approval recorded")
    approved, reviewed, fix = record.get("commit_id"), record.get("reviewed"), record.get("fix")
    if (
        isinstance(reviewed, str)
        and isinstance(fix, str)
        and fix
        and ports.history.unchanged_since(team.repo, current, reviewed)
    ):
        request = record.get("fix_request")
        fold = (
            f"fold {zone} --fix {request}"
            if isinstance(request, str)
            else f"its fix request has no name recorded; approve {change} again with --with-fix"
        )
        die(
            ports,
            f"land-change {change}: held: the fix approved with it at {reviewed} is not folded in yet; {fold}, "
            f"then land it again",
            GATE,
        )
    if approved == current:
        return
    verdict = made_after_approval(ports, team, record, current)
    if verdict is None:
        die(
            ports,
            f"land-change {change}: the order of {current} and its approval at {approved} cannot be shown (a time "
            f"is unreadable); it is not landed",
            GATE,
        )
    if not verdict:
        die(
            ports,
            f"land-change {change}: {current} is older than Kong's newer approval at {approved}, which replaced "
            f"its approval; it is not landed",
            GATE,
        )
    kept = kept_approval(ports, team, zone, approved, current)
    if kept is None:
        team.notify(
            team.c("kong", team.m.get("guard", "Kong")),
            "REQUEST",
            f"{change_id} of zone/{zone} changed since its approval at {approved}; review the added part: "
            f"show {change_id} --since-approval",
        )
        die(ports, f"land-change {change}: changed since its approval at {approved}; Kong reviews it again", GATE)
    with moves_locks.approvals_lock(ports, team):
        if (approval_record(ports, team, zone, current) or {}).get("commit_id") != approved:
            die(ports, f"land-change {change}: its approval at {approved} was dropped; Kong reviews it again", GATE)
        save_kept_approval(ports, team, zone, change_id, current, kept, approved)


def made_after_approval(ports: LandingPorts, team: Team, record: dict, commit: str) -> bool | None:
    """Whether commit was made at or after the record's approval: its committer time (commit_times) against the
    record's "approved" ISO time, compared as timestamps so times written under different UTC offsets compare. True
    when at or after, False when earlier, None when either time cannot be read: commit is empty, git fails (out exits
    through die, so SystemExit) or cannot start (OSError: no such repo folder), the commit has no time, or "approved"
    is missing, not a string, not ISO, or has no UTC offset. check_landing_approval and rerecord_approval refuse a None
    with their own messages; standing_approval keeps no approval for anything but True."""
    if not commit:
        return None
    try:
        made = commit_times(team, [commit], ports=ports)[commit]
    except (SystemExit, OSError, ValueError, IndexError, KeyError):
        return None
    approved = record.get("approved")
    if not isinstance(approved, str):
        return None
    try:
        when = dt.datetime.fromisoformat(approved)
    except ValueError:
        return None
    if when.utcoffset() is None:
        return None
    return made >= when.timestamp()


def standing_approval(ports: LandingPorts, team: Team, zone: str, commit: str | None) -> dict | None:
    """The zone's approval record (approval_record, with commit for an old-form record) when it still stands for
    commit: it names commit, or commit was made at or after it (made_after_approval True) and kept_approval keeps it
    (its own patch is the approved one's, or only Kong's recorded fix since), so added work does not inherit it; a
    library failure in that check keeps nothing. None when it does not, when there is no record, and for an empty commit (a divergent squash), which reads
    nothing. The approval keeps forward only: a commit made before it, or one whose order against it cannot be read,
    does not inherit it."""
    if not commit:
        return None
    record = approval_record(ports, team, zone, commit)
    if record is None:
        return None
    approved = record.get("commit_id")
    if approved == commit:
        return record
    if made_after_approval(ports, team, record, commit) is not True:
        return None
    try:
        return record if kept_approval(ports, team, zone, approved, commit) else None
    except JjError:
        return None


def refuse_conflicted_landing(
    ports: LandingPorts, team: Team, change_id: str, zone: str, landing: Landing, go_on: bool = False
) -> None:
    """The conflicted merge did not move integration (it stays where integration_onto_base put it): the zone's
    coordinator gets the squash back with its conflicted paths; exit 2, or, with go_on (a batch landing its next
    squash), return."""
    team.notify(
        folders_coordinators.zone_coordinator(team, zone),
        "REQUEST",
        f"{change_id} conflicted on {team.integration}: {', '.join(landing.conflicts)}; the squash comes back "
        "with the same change ID to resolve and squash again",
    )
    ports.emit(f"conflicted {change_id}: back to zone/{zone}")
    if landing.resolved:
        ports.emit(f"union-resolved: {', '.join(landing.resolved)}")
    for path in landing.conflicts:
        ports.emit(f"  {path}")
    if not go_on:
        raise SystemExit(CONFLICT)
