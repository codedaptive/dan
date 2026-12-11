from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def record_positions(team: Team, moved: dict[str, str], by: str) -> None:
    """Record where this tool just put guarded refs. A missing record starts from every guarded ref's current
    position, then takes the moved ones. An unreadable or wrongly shaped record is left as it is, so the next landing
    check stops the queue rather than this move absorbing the other ref's position. That case and a failed write
    (OSError) are reported on stderr, not raised."""
    if not team.v55:
        return
    guarded = host.v55_refs(team)
    moved = {ref: sha for ref, sha in moved.items() if ref in guarded}
    if not moved:
        return
    path = team.dir / host.POSITIONS_FILE
    refs = host.recorded_positions(path)
    if refs is None and path.exists():
        print(f"v55 positions not recorded after {by}: {path} is unreadable; the next landing check stops the queue",
              file=host.sys.stderr)
        return
    try:
        host.save_record(path, {"refs": (host.current_positions(team) if refs is None else refs) | moved, "time": host.now(),
                           "by": by})
    except OSError as e:
        print(f"v55 positions not recorded after {by}: {e}; the next landing check stops the queue", file=host.sys.stderr)
