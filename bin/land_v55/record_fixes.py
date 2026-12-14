from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def record_fixes(team: Team, change_id: str, fixes: list[str], zone: str, commit: str) -> None:
    """Record under a squash's change ID in FIXES_FILE what it fixes: first the IDs held under "zone/<zone>" (carried
    there by drop_fixes from a withdrawn squash whose work stays on the zone), then the findings and slow#N follow-ups
    of its --fixes, in order and once each; the held key is removed. publish_landing closes them (close_fixes). A
    rework keeps the change ID (S-2), so a reworked squash keeps its list. The
    file is read and written under FindingsLock: squash calls this after its ZIT lock is released, so another zone's
    squash (record_fixes), a withdraw (drop_fixes) or a publish (close_fixes) may update the file at the same time.
    No fixes and no file: nothing can be held, so it returns before the lock (whose constructor makes the findings
    folder)."""
    path = team.dir / host.FIXES_FILE
    if not fixes and not path.is_file():
        return
    with host.FindingsLock(team):
        record = host.json.loads(path.read_text() or "{}") if path.is_file() else {}
        held = record.pop(f"zone/{zone}", [])
        if not held and not fixes and change_id not in record:
            return
        named = record.setdefault(change_id, [])
        named += [fid for fid in dict.fromkeys(held + fixes) if fid not in named]
        adds = set(held + fixes)
        kept = {fid for key, ids in record.items() if key.startswith("commit/") for fid in ids}
        record[f"commit/{commit}"] = [fid for fid in named if fid in adds or fid in kept]
        host.save_record(path, record)
