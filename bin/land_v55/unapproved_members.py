"""unapproved_members: the members of a waiting landing that may no longer publish (G8's recheck)."""
from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def unapproved_members(team: Team, rec: dict) -> list[dict]:
    """The members of rec (landing_members), in order, that were withdrawn (withdrawn/<change_id>.json, as
    save_withdrawal writes it), have a sent-back round at their commit (sent_back_records) that no approval at that
    commit answers (_approved_after), or were reworked and approved again at another commit (_reworked), on either
    history (SPEC v5.5 §8 step 4). It reads files only: its callers hold the approvals lock, and nothing else runs
    under it."""
    rounds = host.sent_back_records(team)
    return [member for member in host.landing_members(rec)
            if (team.dir / "withdrawn" / f"{member['change_id']}.json").exists()
            or any(r["change_id"] == member["change_id"] and r.get("commit_id") == member["commit"]
                   and not _approved_after(team, member, r) for r in rounds)
            or _reworked(team, member)]


def _reworked(team: Team, member: dict) -> bool:
    """Whether the zone's standing approval (approval_record) names a commit other than the member's and no approval
    of the zone at the member's commit exists, published or not (approval_files; a record with no "zone" counts as the
    member's zone): the squash was approved again at another commit after G6 landed it, and save_approval removed the
    landed commit's record (a plain re-record while the landing waits keeps it, so that is not reworked). No
    standing approval lists nothing here."""
    standing = host.approval_record(team, member["zone"])
    if standing is None or standing.get("commit_id") == member["commit"]:
        return False
    return not any(approval.get("commit_id") == member["commit"]
                   and approval.get("zone", member["zone"]) == member["zone"]
                   for _, approval in host.approval_files(team))


def _approved_after(team: Team, member: dict, round_: dict) -> bool:
    """Whether an approval at the member's commit (approval_files: commit_id is the commit and zone is the member's,
    or an old-form record with no "zone") has "approved" at or after the round's time, published or not (the
    published-inclusive read sent_back_open._approved_since makes, keyed here by commit): a land-verdict pass retried after this squash's approval was marked
    published (publish_landing, base already moved) still finds it.

    send-back drops the approval, so only Kong approving that commit again answers the round; an approval of the zone
    at another commit does not. Bad or unreadable times leave the round open, so nothing publishes on bad data."""
    try:
        sent = host.dt.datetime.fromisoformat(round_["time"])
        if sent.tzinfo is None:
            return False
        return any(host.dt.datetime.fromisoformat(approval["approved"]) >= sent
                   for _, approval in host.approval_files(team)
                   if approval.get("commit_id") == member["commit"]
                   and approval.get("zone", member["zone"]) == member["zone"])
    except (OSError, ValueError, KeyError, TypeError):
        return False
