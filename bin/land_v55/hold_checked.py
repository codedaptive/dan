from __future__ import annotations

from urllib.parse import quote

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def hold_checked(team: Team, keys: list, stopped: set):
    """move_zones's try_lock for the zones keyed in keys ("zone/<z>", None skipped). It takes the zone's ZIT lock
    without waiting, as the library's own does, and yields False when that is held. Else, inside it, it takes the
    zone's landing-hold lock and reads the landing record again (held_zones): a zone whose squash a running landing
    holds goes into stopped and yields False, any other yields True. The hold lock is held until move_zones returns.
    The zone is read from the lock file's name, the ZIT lock prefix and the quoted key, as the library names it."""
    @host.contextmanager
    def try_lock(path: Path) -> Iterator[bool]:
        seam = host.codeteam_jj
        with seam._try_exclusive(path) as free:
            if not free:
                yield False
                return
            zone = {f"{seam.ZIT_LOCK_PREFIX}{quote(key, safe='')}.lock": key
                    for key in keys if key}[path.name].removeprefix("zone/")
            with host.landing_hold_lock(team, zone):
                held = zone in host.held_zones(team)
                if held:
                    stopped.add(zone)
                yield not held
    return try_lock
