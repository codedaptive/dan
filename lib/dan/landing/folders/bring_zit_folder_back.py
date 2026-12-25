from collections.abc import Callable
from pathlib import Path

from dan.landing.folders.set_zit_folder_head import set_zit_folder_head
from dan.ports.landing import LandingPorts


def bring_zit_folder_back(
    ports: LandingPorts, folder: Path, zone: str, refresh: Callable[[LandingPorts, Path], None],
) -> None:
    """Put the zone folder's HEAD back on zone/<zone>, then bring the folder to the branch's tip with refresh. A refusal
    of either raises JjError; the whole step can be run again. The caller holds the zone's ZIT lock and, inside it, its
    change lock."""
    set_zit_folder_head(ports, folder, zone, attached=True)
    refresh(ports, folder)
