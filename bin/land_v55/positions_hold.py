from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def positions_hold(team: Team) -> bool:
    """True when integration or base is not where this tool last put it: the queue stops and lands nothing. The
    orchestrator is told once per stop; putting the refs back or accept-positions (which also writes the publication
    rows of landings base reached) clears it."""
    if not team.v55:
        return False
    path, stopped = team.dir / host.POSITIONS_FILE, team.dir / host.STOPPED_FILE
    current = host.current_positions(team)
    if not path.exists():
        host.save_record(path, {"refs": current, "time": host.now(), "by": "queue-run first run"})
        return False
    # Unreadable or wrongly shaped: a mismatch, so the queue stops and accept-positions rewrites it.
    recorded = host.recorded_positions(path) or {}
    if all(sha == recorded.get(ref) for ref, sha in current.items()):
        stopped.unlink(missing_ok=True)
        return False
    if stopped.exists():
        return True
    moves = "; ".join(f"{ref} is at {sha or 'nothing'}, recorded {recorded.get(ref) or 'nothing'}"
                      for ref, sha in current.items())
    team.notify(team.c("orchestrator", "orc"), "REQUEST",
                f"v55 guard: {moves}. A ref moved outside codeteam-land, so the landing queue is stopped and lands "
                f"nothing until the refs are back at their recorded positions or the orchestrator runs "
                f"`codeteam-land {team.manifest} accept-positions`.")
    host.save_record(stopped, {"time": host.now(), "current": current, "recorded": recorded})
    print(f"v55 guard: landing queue stopped: {moves}", file=host.sys.stderr)
    return True
