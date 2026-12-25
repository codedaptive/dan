from pathlib import Path

from buildq.wiring import LocalQueue
from buildq.install_service import install_service
from dan.buildq.watchdog.check import check
from dan.buildq.watchdog.install import install


def watchdog(root: Path, argv: list[str]) -> int:
    ports = LocalQueue(root)
    if argv == ["install"]:
        return install_service(install, ports)
    check(ports)
    return 0
