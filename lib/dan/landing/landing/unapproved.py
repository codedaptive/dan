from __future__ import annotations

import datetime as dt

import dan.landing.approval.returns as approval_returns
import dan.landing.landing.assemble as landing_assemble
import dan.landing.landing.membership as landing_membership
import dan.landing.landing.waiting as landing_waiting
from dan.landing.approval.records import approval_files, approval_record
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team


def unapproved_members(ports: LandingPorts, team: Team, rec: dict) -> list[dict]:
    """The members of rec (landing_members), in order, that were withdrawn (withdrawn/<change_id>.json, as
    save_withdrawal writes it), have a sent-back round at their commit (sent_back_records) that no approval at that
    commit answers (_approved_after), or were reworked and approved again at another commit (_reworked), on either
    history (SPEC v5.5 §8 step 4). It reads files only: its callers hold the approvals lock, and nothing else runs
    under it."""
    rounds = approval_returns.sent_back_records(ports, team)
    return [
        member
        for member in landing_membership.landing_members(rec)
        if ports.files.exists(team.dir / "withdrawn" / f"{member['change_id']}.json")
        or any(
            r["change_id"] == member["change_id"]
            and r.get("commit_id") == member["commit"]
            and not _approved_after(ports, team, member, r)
            for r in rounds
        )
        or _reworked(ports, team, member)
    ]


def _reworked(ports: LandingPorts, team: Team, member: dict) -> bool:
    """Whether the zone's standing approval (approval_record) names a commit other than the member's and no approval
    of the zone at the member's commit exists, published or not (approval_files; a record with no "zone" counts as the
    member's zone): the squash was approved again at another commit after G6 landed it, and save_approval removed the
    landed commit's record (a plain re-record while the landing waits keeps it, so that is not reworked). No
    standing approval lists nothing here."""
    standing = approval_record(ports, team, member["zone"])
    if standing is None or standing.get("commit_id") == member["commit"]:
        return False
    return not any(
        approval.get("commit_id") == member["commit"] and approval.get("zone", member["zone"]) == member["zone"]
        for _, approval in approval_files(ports, team)
    )


def _approved_after(ports: LandingPorts, team: Team, member: dict, round_: dict) -> bool:
    """Whether an approval at the member's commit (approval_files: commit_id is the commit and zone is the member's,
    or an old-form record with no "zone") has "approved" at or after the round's time, published or not (the
    published-inclusive read sent_back_open._approved_since makes, keyed here by commit): a land-verdict pass retried after this squash's approval was marked
    published (publish_landing, base already moved) still finds it.

    send-back drops the approval, so only Kong approving that commit again answers the round; an approval of the zone
    at another commit does not. Bad or unreadable times leave the round open, so nothing publishes on bad data."""
    try:
        sent = dt.datetime.fromisoformat(round_["time"])
        if sent.tzinfo is None:
            return False
        return any(
            dt.datetime.fromisoformat(approval["approved"]) >= sent
            for _, approval in approval_files(ports, team)
            if approval.get("commit_id") == member["commit"] and approval.get("zone", member["zone"]) == member["zone"]
        )
    except (OSError, ValueError, KeyError, TypeError):
        return False


def reland_rest(ports: LandingPorts, team: Team, rest: list[dict], step: str = "land-verdict") -> bool:
    """Land the members of rest again (land_batch: skips and conflicts as at G6); each keeps the no_build label it had
    in the batch that went back. The code changed, so G7 runs again in full: nothing is published, and the landed
    record goes to wait_for_verdict under step (it saves the record in LANDING_FILE and prints G7's steps, or
    publishes an all-comment-only rest at once). The G7 failures owed in OWED_FILE stay there; the landed record's
    publish files them. Returns whether any member landed; none landed: nothing is saved or published, and filing what
    is owed is left to the caller."""
    folder, landed = landing_assemble.land_batch(
        ports,
        team,
        [member["change_id"] for member in rest],
        zones={member["change_id"]: member["zone"] for member in rest},
    )
    if landed is None:
        return False
    labels = {member["change_id"]: member["no_build"] for member in rest if "no_build" in member}
    for member in landing_membership.landing_members(landed):
        if member["change_id"] in labels:
            member["no_build"] = labels[member["change_id"]]
    landing_waiting.wait_for_verdict(
        ports, team, None if "batch" in landed else landed["change_id"], landed, folder, step
    )
    return True
