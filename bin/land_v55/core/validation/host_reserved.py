# host_reserved: runs in bin/codeteam-land's namespace, loaded by land_v55/core.
from dan.timefmt.display import clock_text

_RESERVATION_SAID: set[tuple] = set()


def host_reserved(host: str, C: str) -> dict | None:
    """The live reservation of Stage 6's host (D510), said once per reservation and commit in the runner's log."""
    held = HostReservation(HERE.parent / "run").held(host, time.time())
    if held and (key := (host, held.get("by"), held.get("since"), C)) not in _RESERVATION_SAID:
        _RESERVATION_SAID.add(key)
        until = clock_text(time.localtime(float(held["until"])))
        print(f"Stage 6 at {C[:10]} waits: {host} is reserved by {held.get('by')} until {until} ({held.get('reason')})",
              flush=True)
    return held
