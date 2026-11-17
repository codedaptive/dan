"""sent_back_records: every record of the findings Kong sent back (SPEC v5.5 §7.3), approved since or not."""
from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def sent_back_records(team: Team) -> list[dict]:
    """The records of sent-back/*.json in file-name order, as parsed; [] when the folder is missing.

    A record that cannot be read, is not JSON, or is not of the shape _well_formed checks, is skipped whole: the
    readers rely on every field, and send-back writes the record whole, so a malformed one is damaged like non-JSON."""
    records = []
    for path in sorted((team.dir / "sent-back").glob("*.json")):
        try:
            record = host.json.loads(path.read_text())
        except (OSError, ValueError):
            continue
        if _well_formed(record):
            records.append(record)
    return records


def _well_formed(record: object) -> bool:
    """Whether record is an object with str change_id, commit_id and zone, and findings a list of objects each with
    a str where, a severity and a str what."""
    return (isinstance(record, dict)
            and all(isinstance(record.get(key), str) for key in ("change_id", "commit_id", "zone"))
            and isinstance(record.get("findings"), list)
            and all(isinstance(f, dict) and isinstance(f.get("where"), str) and "severity" in f
                    and isinstance(f.get("what"), str) for f in record["findings"]))
