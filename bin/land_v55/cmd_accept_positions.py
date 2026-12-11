from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def cmd_accept_positions(team, a):
    if not team.v55:
        host.die("[land] v55 is off: there are no guarded positions to accept")
    with host.Lock(team):
        current = host.current_positions(team)
        host.save_record(team.dir / host.POSITIONS_FILE, {"refs": current, "time": host.now(), "by": "accept-positions"})
        (team.dir / host.STOPPED_FILE).unlink(missing_ok=True)
    for ref, sha in current.items():
        print(f"{ref} {sha or '(missing)'}")
