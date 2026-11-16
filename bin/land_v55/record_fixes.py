from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def record_fixes(team: Team, change_id: str, fixes: list[str]) -> None:
    """Add the findings and slow#N follow-ups a squash fixes to FIXES_FILE under its change ID, in order and once each; publish_landing
    closes them (close_fixes). A rework keeps the change ID (S-2), so a reworked squash keeps its list. No fixes, no
    write. The file is read and written under FindingsLock: squash calls this after its ZIT lock is released, so
    another zone's squash (record_fixes) or a publish (close_fixes) may update the file at the same time."""
    if not fixes:
        return
    path = team.dir / host.FIXES_FILE
    with host.FindingsLock(team):
        record = host.json.loads(path.read_text() or "{}") if path.is_file() else {}
        named = record.setdefault(change_id, [])
        named += [fid for fid in dict.fromkeys(fixes) if fid not in named]
        host.save_record(path, record)
