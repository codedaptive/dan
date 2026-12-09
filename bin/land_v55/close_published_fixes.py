from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def close_published_fixes(team: Team, change_id: str) -> None:
    """Close the findings and slow-tests follow-ups change_id fixes, then retry each leftover: every other entry in
    FIXES_FILE whose change is published, in the file's order. Each ID closed is printed; a close that fails is one
    stderr line and the next goes on, so the publish, which has happened, never stops here. change_id's own close
    reports OSError and ValueError; a leftover's reports any Exception. Entries of unpublished changes are left."""
    _close_one(team, change_id, (OSError, ValueError))
    for leftover in _leftovers(team, change_id):
        _close_one(team, leftover, Exception)


def _close_one(team: Team, change_id: str,
               errors: type[Exception] | tuple[type[Exception], ...]) -> None:
    """close_fixes for change_id, printing each ID closed; an exception of the `errors` kind is one stderr line."""
    try:
        closed = host.close_fixes(team, change_id)
    except errors as e:
        print(f"findings fixed by {change_id} not closed: {e}", file=host.sys.stderr)
        return
    for fid in closed:
        print(f"closed {fid} (fixed by {change_id})")


def _leftovers(team: Team, change_id: str) -> list[str]:
    """The FIXES_FILE keys other than change_id that a PUBLISHED_FILE row names, in the file's order. The map is read
    under FindingsLock, released before any close; no map: [] and no lock, since FindingsLock's constructor makes the
    findings folder. A map or published log that cannot be read is one stderr line and []: any exception while
    reading or filtering them, such as a file that fails to open, text that is not JSON, a map that is not a JSON
    object, or a published row that is not one."""
    path = team.dir / host.FIXES_FILE
    if not path.is_file():
        return []
    try:
        with host.FindingsLock(team):
            fixes = host.json.loads(path.read_text() or "{}")
        published = {row.get("change_id") for row in host.published_rows(team)}
        return [cid for cid in fixes.keys() if cid != change_id and cid in published]
    except Exception as e:
        print(f"published changes' findings not retried: {e}", file=host.sys.stderr)
        return []
