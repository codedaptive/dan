"""sent_back_open: the findings Kong sent back (SPEC v5.5 §7.3) that he has not approved since and has not dropped,
one entry per finding."""
from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def sent_back_open(team: Team, zone: str | None) -> list[dict]:
    """Each finding of each open round of the sent-back/<change_id>.json records, sorted by change ID, rounds oldest
    first within one and each round's findings in order; with zone, only that zone's rounds.

    A round is closed when an approval of its zone is at or after its time (_approved_since), or when a later round of
    the same change has a previous_approval: send-back removes the approval, so an approval there postdates the
    earlier round. A dropped round (sent-back-drop) is not listed; its previous_approval, if any, still closes the earlier
    rounds. The rounds come from sent_back_records, which skips whole any record that cannot be read, is not JSON or is malformed, since
    the listing's printer and --json readers rely on every field."""
    held = [r for r in _unsuperseded(host.sent_back_records(team))
            if "dropped" not in r and (not zone or r["zone"] == zone) and not _approved_since(team, r)]
    return [{"change_id": r["change_id"], "commit_id": r["commit_id"], "zone": r["zone"], "where": f["where"],
             "severity": f["severity"], "what": f["what"], "time": r.get("time")}
            for r in sorted(held, key=lambda r: r["change_id"]) for f in r["findings"]]


def _unsuperseded(rounds: list[dict]) -> list[dict]:
    """rounds, in their order, without each round that a later round of the same change shows approved since: one
    with a non-null previous_approval."""
    approved_later: set[str] = set()
    kept = []
    for r in reversed(rounds):
        if r["change_id"] not in approved_later:
            kept.append(r)
        if r.get("previous_approval") is not None:
            approved_later.add(r["change_id"])
    return kept[::-1]


def _approved_since(team: Team, record: dict) -> bool:
    """Whether an approval of the round's zone (approval_files: any record with its "zone", published or not), or the
    old-form approvals/<change_id>.json of its change, is at or after the round's time.

    send-back removes the approval, so an approval newer than the round can only be Kong approving again; a newer
    commit alone (a re-squash) does not resolve the findings. Any bad data here keeps the round listed, so a finding
    is never hidden by it."""
    try:
        sent = host.dt.datetime.fromisoformat(record["time"])
        if sent.tzinfo is None:
            return False
        return any(host.dt.datetime.fromisoformat(approval["approved"]) >= sent
                   for path, approval in host.approval_files(team)
                   if approval.get("zone") == record["zone"]
                   or ("zone" not in approval and path.stem == record["change_id"]))
    except (OSError, ValueError, KeyError, TypeError):
        return False
