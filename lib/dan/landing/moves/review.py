from __future__ import annotations

import dan.landing.approval.storage as approval_storage
import dan.landing.approval.verify as approval_verify
import dan.landing.landing.integration as landing_integration
import dan.landing.moves.save as moves_save
import dan.landing.publication.followups as publication_followups
from dan.landing.approval.retention import (
    kept_approval,
    save_kept_approval,
    unkept_approval,
)
from dan.landing.records.policy_shadow import policy_shadow
from dan.model.errors import JjError
from dan.model.history import ZoneMove
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team


def keep_moved_approval(
    ports: LandingPorts, team: Team, key: str, move: ZoneMove, base: str, change_id: str | None, approved: str | None
) -> None:
    """A moved zone's changed squash keeps its approval (at approved, read before the move) when kept_approval keeps
    it (the diff unchanged since the approved commit, S-3, or only Kong's recorded fix since the approved commit,
    S-64), else goes to Kong, who is told the squash by change_id; a library failure in that check goes to Kong too, rather
    than raising and stopping the later zones' reports and the moves record. The kept approval is re-recorded through
    rerecord_if_approved (the check stays outside its lock), so an approval dropped during the move stays dropped."""
    zone = key.removeprefix("zone/")
    try:
        kept = None if approved is None else kept_approval(ports, team, zone, approved, move.squash_commit)
    except JjError:
        kept = None
    if kept is None:
        ask_moved_review(ports, team, key, change_id, base, approved, move.squash_commit)
        policy_shadow(ports, team, "land", team.integration, move.squash_commit, zone, "moved-approval")(False)
        return
    rerecorded = moves_save.rerecord_if_approved(
        ports,
        team,
        zone,
        approved,
        lambda: save_kept_approval(ports, team, zone, change_id, move.squash_commit, kept, approved, moved=True),
    )
    policy_shadow(ports, team, "land", team.integration, move.squash_commit, zone, "moved-approval")(rerecorded)


def recheck_moved_approval(ports: LandingPorts, team: Team, key: str, base: str, change_id: str) -> None:
    """For a moved zone whose approval stood before the move but whose move named no settled squash (squash None or
    "conflicted", which report_moved_zone does not re-record): read the zone's squash commit after the move
    (zone_squash_commit) and, when the approval no longer stands for it (standing_approval), print "<key>: approval
    not re-recorded: <reason>" (unkept_approval) and ask Kong to review the squash out, change_id
    (ask_moved_review). With no approval record left (dropped during the move) it stays dropped: nothing is printed
    or sent."""
    zone = key.removeprefix("zone/")
    commit = landing_integration.zone_squash_commit(ports, team, zone)
    if approval_verify.standing_approval(ports, team, zone, commit) is not None:
        return
    reason = unkept_approval(ports, team, zone, change_id, commit)
    if reason is None:
        return
    ports.emit(f"{key}: approval not re-recorded: {reason}")
    ask_moved_review(
        ports, team, key, change_id, base, approval_storage.approved_commit(ports, team, zone, commit), commit
    )


def ask_moved_review(
    ports: LandingPorts,
    team: Team,
    key: str,
    change_id: str | None,
    base: str,
    approved: str | None,
    commit: str | None,
) -> None:
    """Send Kong (the guard) a REQUEST to review key's squash out (change_id), whose approval did not survive its
    move onto base: keep_moved_approval for a changed squash whose approval it cannot keep, recheck_moved_approval
    for one whose move left no settled squash."""
    team.notify(
        team.c("kong", team.m.get("guard", "Kong")),
        "REQUEST",
        f"{change_id} of {key} changed in the move onto {base}; review it: show {change_id} --since-approval"
        + _joined_requests(ports, team, approved, commit),
    )


def _joined_requests(ports: LandingPorts, team: Team, approved: str | None, commit: str | None) -> str:
    unknown = "; the requests joined since the approval are unknown"
    if approved is None or commit is None:
        return unknown
    before = publication_followups.squash_wos(ports, team.repo, approved)
    if before is None:
        return unknown
    after = publication_followups.squash_wos(ports, team.repo, commit)
    if after is None:
        return unknown
    names = sorted(set(after).difference(before))
    if not names:
        return "; no request joined since the approval"
    return "; requests joined since the approval: " + ", ".join(names)
