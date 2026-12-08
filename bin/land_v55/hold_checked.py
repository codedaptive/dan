from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def hold_checked(team: Team, keys: list, stopped: set):
    """move_zones's try_lock for the zones keyed in keys ("zone/<z>", None skipped). It takes the zone's ZIT lock
    without waiting, as the library's own does, and yields False when that is held. Else, inside it, it takes the
    zone's landing-hold lock and reads the landing record again (held_zones): a zone whose squash a running landing
    holds goes into stopped and yields False, any other yields True. The hold lock is held until the library's block for
    that zone ends (under history "ccwuji", until move_zones returns)."""
    @host.contextmanager
    def try_lock(path: Path) -> Iterator[bool]:
        jj = host.codeteam_jj
        with jj._try_exclusive(path) as free:
            if not free:
                yield False
                return
            zone = {jj._zone_file(team.repo, jj.ZIT_LOCK_PREFIX, key, ".lock"): key
                    for key in keys if key}[path].removeprefix("zone/")
            with host.landing_hold_lock(team, zone):
                held = zone in host.held_zones(team)
                if held:
                    stopped.add(zone)
                yield not held
    return try_lock
