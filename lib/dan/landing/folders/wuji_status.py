from pathlib import Path

from dan.ports.landing import LandingPorts


def wuji_status(ports: LandingPorts, tree: Path | str) -> dict:
    return ports.history.codeteam_ccwuji(["status"], tree, actor=None)
