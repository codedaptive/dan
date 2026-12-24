from __future__ import annotations

import datetime as dt
import json
from pathlib import Path

import dan.landing.moves.locks as moves_locks
from dan.landing.approval.records import approval_files
from dan.landing.folders.guards import require_v55
from dan.landing.landing.workspace import Lock
from dan.landing.shared.commands import die, now
from dan.landing.shared.records import save_record
from dan.paths.env_name import env_name
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team
from dan.zone.storage import is_file


def sent_back_commit(ports: LandingPorts, team: Team, change_id: str) -> str | None:
    """The commit ID Kong last sent the change back at (SPEC v5.5 §7.3), or None when it was never sent back."""
    path = team.dir / "sent-back" / f"{change_id}.json"
    return json.loads(ports.files.read_text(path))["commit_id"] if is_file(path, ports=ports) else None


def sent_back_record(ports: LandingPorts, path: Path) -> dict | None:
    """The record at path as parsed, or None when it cannot be read, is not JSON, or is malformed.

    The top-level fields are the latest round; "earlier", when present, lists the change's prior rounds oldest first.
    Well-formed: an object with str change_id, commit_id and zone and well-formed findings, and "earlier" absent or a
    list of objects each with str commit_id and zone and well-formed findings. Readers rely on every one of these
    fields, and send-back writes the record whole, so a malformed record counts as damaged, like non-JSON."""
    try:
        record = json.loads(ports.files.read_text(path))
    except (OSError, ValueError):
        return None
    if not (isinstance(record, dict) and isinstance(record.get("change_id"), str) and _round_well_formed(record)):
        return None
    earlier = record.get("earlier", [])
    if not (isinstance(earlier, list) and all(isinstance(r, dict) and _round_well_formed(r) for r in earlier)):
        return None
    return record


def _round_well_formed(round_: dict) -> bool:
    """Whether round_ has str commit_id and zone, and findings a list of objects each with a str where, a severity and
    a str what."""
    return (
        all(isinstance(round_.get(key), str) for key in ("commit_id", "zone"))
        and isinstance(round_.get("findings"), list)
        and all(
            isinstance(f, dict)
            and isinstance(f.get("where"), str)
            and "severity" in f
            and isinstance(f.get("what"), str)
            for f in round_["findings"]
        )
    )


def sent_back_records(ports: LandingPorts, team: Team) -> list[dict]:
    """One entry per round of the records of sent-back/*.json, files in file-name order; [] when the folder is missing.

    Within a file the earlier rounds come oldest first, each with the record's change_id added, then the latest: the
    record without "earlier", every other field kept. A file sent_back_record rejects (unreadable, not JSON or
    malformed) is skipped whole."""
    rounds = []
    for path in sorted(ports.files.glob(team.dir / "sent-back", "*.json")):
        record = sent_back_record(ports, path)
        if record is None:
            continue
        rounds.extend({**r, "change_id": record["change_id"]} for r in record.get("earlier", []))
        rounds.append({key: value for key, value in record.items() if key != "earlier"})
    return rounds


def sent_back_open(ports: LandingPorts, team: Team, zone: str | None) -> list[dict]:
    """Each finding of each open round of the sent-back/<change_id>.json records, sorted by change ID, rounds oldest
    first within one and each round's findings in order; with zone, only that zone's rounds.

    A round is closed when an approval of its zone is at or after its time (_approved_since), or when a later round of
    the same change has a previous_approval: send-back removes the approval, so an approval there postdates the
    earlier round. A dropped round (sent-back-drop) is not listed; its previous_approval, if any, still closes the earlier
    rounds. The rounds come from sent_back_records, which skips whole any record that cannot be read, is not JSON or is malformed, since
    the listing's printer and --json readers rely on every field."""
    held = [
        r
        for r in _unsuperseded(sent_back_records(ports, team))
        if "dropped" not in r and (not zone or r["zone"] == zone) and not _approved_since(ports, team, r)
    ]
    return [
        {
            "change_id": r["change_id"],
            "commit_id": r["commit_id"],
            "zone": r["zone"],
            "where": f["where"],
            "severity": f["severity"],
            "what": f["what"],
            "time": r.get("time"),
        }
        for r in sorted(held, key=lambda r: r["change_id"])
        for f in r["findings"]
    ]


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


def _approved_since(ports: LandingPorts, team: Team, record: dict) -> bool:
    """Whether an approval of the round's zone (approval_files: any record with its "zone", published or not), or the
    old-form approvals/<change_id>.json of its change, is at or after the round's time.

    send-back removes the approval, so an approval newer than the round can only be Kong approving again; a newer
    commit alone (a re-squash) does not resolve the findings. Any bad data here keeps the round listed, so a finding
    is never hidden by it."""
    try:
        sent = dt.datetime.fromisoformat(record["time"])
        if sent.tzinfo is None:
            return False
        return any(
            dt.datetime.fromisoformat(approval["approved"]) >= sent
            for path, approval in approval_files(ports, team)
            if approval.get("zone") == record["zone"] or ("zone" not in approval and path.stem == record["change_id"])
        )
    except (OSError, ValueError, KeyError, TypeError):
        return False


def cmd_sent_back_drop(ports: LandingPorts, team, a):
    """Mark the latest round of sent-back/<change>.json dropped, with who dropped it, the required reason and when, so
    findings --open stops listing it; otherwise only Kong's next approval of the zone closes a round. The record's
    other fields, its earlier rounds included, stay as they are, and so does the dropped round: findings-count still
    counts it, show --since-approval still reads its commit, and G8's recheck (unapproved_members) still holds a
    landing member at its commit until Kong approves again, since send-back removed the approval. The read, the checks
    and the write run under the landing lock and, inside it, the approvals lock (landing then approvals, as in G8), the
    lock send-back writes its round under, so neither write loses the other's. Refused (die) when the change has
    no sent-back record, the file is not one, or its latest round is already dropped."""
    require_v55(ports, "sent-back-drop", team)
    with Lock(ports, team), moves_locks.approvals_lock(ports, team):
        path = team.dir / "sent-back" / f"{a.change}.json"
        record = sent_back_record(ports, path) if ports.files.exists(path) else None
        if record is None:
            die(ports, f"sent-back-drop {a.change}: no sent-back record at {path}")
        if "dropped" in record:
            die(ports, f"sent-back-drop {a.change}: its latest round is already dropped")
        record["dropped"] = {"by": ports.env.get(env_name("CODETEAM_SESSION"), "?"), "reason": a.reason, "time": now(ports)}
        save_record(ports, path, record)
    ports.emit(f"sent-back {a.change}: latest round dropped")
