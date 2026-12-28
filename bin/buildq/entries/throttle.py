import os
from pathlib import Path

from buildq.wiring import LocalQueue
from dan.buildq.watchdog.throttle import throttle


def throttle_entry(root: Path, argv: list[str]) -> int:
    throttle(LocalQueue(root), cores=os.cpu_count() or 1, load=os.getloadavg()[0])
    return 0
