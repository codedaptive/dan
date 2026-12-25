from collections.abc import Callable
from pathlib import Path

from dan.landing.folders.bring_zit_folder_back import bring_zit_folder_back
from dan.landing.folders.lock_wait_deadline import lock_wait_deadline
from dan.landing.folders.refusal_fault import refusal_fault
from dan.landing.folders.zones import ccwuji_folder_retry
from dan.landing.moves.change_lock import change_lock
from dan.model.errors import JjError
from dan.model.wuji import lock_held
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team


def restore_zone_folder(
    ports: LandingPorts, team: Team, folder: Path, zone: str,
    owed: dict[Callable[[LandingPorts, Path], None], JjError | None],
) -> str | None:
    """Retry the end step a run still owes: the folder's HEAD back on the zone's branch, then the owed refresh.
    Wait outside the ZIT lock and take it, and the zone's change lock inside it, anew for each attempt.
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
        with ports.history.zit_lock(team.repo, f"zone/{zone}"), change_lock(ports, team, zone):
            bring_zit_folder_back(ports, folder, zone, step)

    def overdue(e: JjError, elapsed: float) -> None:
        line = lock_held(e.answer)
        assert line is not None
        holder = line[line.rfind("/", 0, line.index(".lock is held by")) + 1:]
        refusal_fault(ports, folder, f"zone folder restore waited for ccwuji's lock: {holder}", elapsed)

    started = ports.clock.now()
    try:
        ccwuji_folder_retry(ports, attempt, f"zit {zone}", deadline=lock_wait_deadline(team), overdue=overdue)
    except JjError as e:
        reason = f"zone folder not brought back to its zone: {e}"
        refusal_fault(ports, folder, reason, ports.clock.now() - started)
        return reason
    return None
