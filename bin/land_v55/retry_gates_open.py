from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def retry_gates_open(team: Team) -> bool:
    """Whether a queue-run pass retries the recorded zone moves (retry_zone_moves) before it takes the landing lock:
    a [land] v55 team, no restart pending, and integration and base where this tool recorded them (current_positions
    equal to POSITIONS_FILE's refs), or no POSITIONS_FILE yet. An unreadable record is a mismatch. It only reads: the
    notice, STOPPED_FILE and a first run's record stay with positions_hold under the lock, since writing them here
    could see a publish between its move of base and its record_positions and stop the queue for nothing."""
    if not team.v55 or (team.dir / "restart" / "queue-run.json").exists():
        return False
    path = team.dir / host.POSITIONS_FILE
    return not path.exists() or host.current_positions(team) == host.recorded_positions(path)
