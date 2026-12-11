"""cmd_sent_back_drop: drop the latest round of a change's sent-back record, filed in error (SPEC v5.5 §7.3)."""
from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def cmd_sent_back_drop(team, a):
    """Mark the latest round of sent-back/<change>.json dropped, with who dropped it, the required reason and when, so
    findings --open stops listing it; otherwise only Kong's next approval of the zone closes a round. The record's
    other fields, its earlier rounds included, stay as they are, and so does the dropped round: findings-count still
    counts it, show --since-approval still reads its commit, and G8's recheck (unapproved_members) still holds a
    landing member at its commit until Kong approves again, since send-back removed the approval. The read, the checks
    and the write run under the landing lock and, inside it, the approvals lock (landing then approvals, as in G8), the
    lock send-back writes its round under, so neither write loses the other's. Refused (host.die) when the change has
    no sent-back record, the file is not one, or its latest round is already dropped."""
    host.require_v55("sent-back-drop", team)
    with host.Lock(team), host.approvals_lock(team):
        path = team.dir / "sent-back" / f"{a.change}.json"
        record = host.sent_back_record(path) if path.exists() else None
        if record is None:
            host.die(f"sent-back-drop {a.change}: no sent-back record at {path}")
        if "dropped" in record:
            host.die(f"sent-back-drop {a.change}: its latest round is already dropped")
        record["dropped"] = {"by": host.os.environ.get("CODETEAM_SESSION", "?"), "reason": a.reason,
                             "time": host.now()}
        host.save_record(path, record)
    print(f"sent-back {a.change}: latest round dropped")
