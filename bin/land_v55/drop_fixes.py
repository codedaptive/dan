from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def drop_fixes(team: Team, change_id: str) -> None:
    """At the withdraw of change_id: take its entry out of FIXES_FILE. A withdrawn squash is never published, so
    close_fixes would never take the entry; the findings it names stay open, since the withdrawn work fixed nothing.
    No entry: no write. The file is read and written under FindingsLock: a squash's record_fixes and a publish's
    close_fixes write the same file."""
    path = team.dir / host.FIXES_FILE
    if not path.is_file():
        return
    with host.FindingsLock(team):
        record = host.json.loads(path.read_text() or "{}")
        if change_id in record:
            record.pop(change_id)
            host.save_record(path, record)
