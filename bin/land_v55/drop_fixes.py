from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def drop_fixes(team: Team, change_id: str, zone: str) -> None:
    """At the withdraw of change_id: carry its FIXES_FILE entry to the key "zone/<zone>", after any IDs already held
    there, once each. The withdrawn work stays on the zone, so the zone's next squash still fixes what it named:
    record_fixes moves the held IDs onto that squash's change ID, whose publish closes them (close_fixes). The held key
    is never closed by itself: publish_landing's leftover pass reads only keys a PUBLISHED_FILE row names. No file or
    no entry: no write. The file is read and written under FindingsLock: a squash's record_fixes and a publish's
    close_fixes write the same file."""
    path = team.dir / host.FIXES_FILE
    if not path.is_file():
        return
    with host.FindingsLock(team):
        record = host.json.loads(path.read_text() or "{}")
        if change_id not in record:
            return
        held = record.setdefault(f"zone/{zone}", [])
        held += [fid for fid in dict.fromkeys(record.pop(change_id)) if fid not in held]
        host.save_record(path, record)
