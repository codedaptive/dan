"""sent_back_records: every round of the findings Kong sent back (SPEC v5.5 §7.3), approved since or not."""
from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def sent_back_records(team: Team) -> list[dict]:
    """One entry per round of the records of sent-back/*.json, files in file-name order; [] when the folder is missing.

    Within a file the earlier rounds come oldest first, each with the record's change_id added, then the latest: the
    record without "earlier", every other field kept. A file sent_back_record rejects (unreadable, not JSON or
    malformed) is skipped whole."""
    rounds = []
    for path in sorted((team.dir / "sent-back").glob("*.json")):
        record = host.sent_back_record(path)
        if record is None:
            continue
        rounds.extend({**r, "change_id": record["change_id"]} for r in record.get("earlier", []))
        rounds.append({key: value for key, value in record.items() if key != "earlier"})
    return rounds
