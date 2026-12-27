from collections.abc import Callable
from pathlib import Path

from dan.landing.folders.zones import ccwuji_folder_retry
from dan.landing.landing.refusal_fault import refusal_fault
from dan.manifest.lock_wait_deadline import lock_wait_deadline
from dan.model.errors import JjError
from dan.model.wuji import lock_held
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team


def restore_zone_folder(
    ports: LandingPorts, team: Team, folder: Path, zone: str,
    owed: dict[Callable[[LandingPorts, Path], None], JjError | None],
) -> str | None:
    """Wait outside the ZIT lock and take it anew for each restore attempt.
    Report the holder once at the lock-wait deadline and keep waiting.
    Log and return any lasting refusal.
    """
    if not owed:
        return None
    step, refused = owed.popitem()
    pending = [refused] if refused is not None else []

    def attempt() -> None:
        if pending:
            raise pending.pop()
        with ports.history.zit_lock(team.repo, f"zone/{zone}"):
            step(ports, folder)

    def overdue(e: JjError, elapsed: float) -> None:
        refusal_fault(ports, team, folder,
                      f"zone folder restore waited for ccwuji's lock: {lock_held(e.answer)}", elapsed)

    started = ports.clock.now()
    try:
        ccwuji_folder_retry(ports, attempt, f"zit {zone}", deadline=lock_wait_deadline(team.m), overdue=overdue)
    except JjError as e:
        reason = f"zone folder not brought back to its zone: {e}"
        refusal_fault(ports, team, folder, reason, ports.clock.now() - started)
        return reason
    return None
