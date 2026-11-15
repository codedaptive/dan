"""sent_back_open: the findings Kong sent back (SPEC v5.5 §7.3) that he has not approved since, one entry per finding."""
from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def sent_back_open(team: Team, zone: str | None) -> list[dict]:
    """Each finding of each sent-back/<change_id>.json record not yet resolved, sorted by change ID and in the record's
    order within one; with zone, only that zone's.

    A record that cannot be read, is not JSON, or is not of the shape _well_formed checks, is skipped whole: the
    listing's printer and --json readers rely on every field, and send-back writes the record whole, so a malformed one
    is damaged like non-JSON."""
    records = []
    for path in sorted((team.dir / "sent-back").glob("*.json")):
        try:
            record = host.json.loads(path.read_text())
        except (OSError, ValueError):
            continue
        if _well_formed(record):
            records.append(record)
    held = [r for r in records if (not zone or r["zone"] == zone) and not _approved_since(team, r)]
    return [{"change_id": r["change_id"], "commit_id": r["commit_id"], "zone": r["zone"], "where": f["where"],
             "severity": f["severity"], "what": f["what"], "time": r.get("time")}
            for r in sorted(held, key=lambda r: r["change_id"]) for f in r["findings"]]


def _well_formed(record: object) -> bool:
    """Whether record is an object with str change_id, commit_id and zone, and findings a list of objects each with
    a str where, a severity and a str what."""
    return (isinstance(record, dict)
            and all(isinstance(record.get(key), str) for key in ("change_id", "commit_id", "zone"))
            and isinstance(record.get("findings"), list)
            and all(isinstance(f, dict) and isinstance(f.get("where"), str) and "severity" in f
                    and isinstance(f.get("what"), str) for f in record["findings"]))


def _approved_since(team: Team, record: dict) -> bool:
    """Whether the change's approval is at or after the record's time.

    send-back removes the approval, so an approval newer than the record can only be Kong approving again; a newer
    commit alone (a re-squash) does not resolve the findings. Any bad data here keeps the record listed, so a finding
    is never hidden by it."""
    try:
        approved = host.json.loads((team.dir / "approvals" / f"{record['change_id']}.json").read_text())["approved"]
        sent = host.dt.datetime.fromisoformat(record["time"])
        return sent.tzinfo is not None and host.dt.datetime.fromisoformat(approved) >= sent
    except (OSError, ValueError, KeyError, TypeError):
        return False
