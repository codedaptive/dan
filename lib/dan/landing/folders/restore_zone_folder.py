from collections.abc import Callable
from pathlib import Path

from dan.landing.folders.zones import ccwuji_folder_retry
from dan.model.errors import JjError
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team


def restore_zone_folder(
    ports: LandingPorts, team: Team, folder: Path, zone: str,
    owed: dict[Callable[[LandingPorts, Path], None], JjError | None],
) -> str | None:
    if not owed:
        return None
    step, refused = owed.popitem()
    pending = [refused] if refused is not None else []

    def attempt() -> None:
        if pending:
            raise pending.pop()
        with ports.history.zit_lock(team.repo, f"zone/{zone}"):
            step(ports, folder)

    try:
        ccwuji_folder_retry(ports, attempt, f"zit {zone}")
    except JjError as e:
        return f"zone folder not brought back to its zone: {e}"
    return None
