from __future__ import annotations

import re
from typing import TYPE_CHECKING

from dan.buildq.slot.ps_guard import PsGuard
from dan.buildq.slot.ps_timeout import PS_TIMEOUT_S
from dan.model.errors import ProcessError
from dan.paths.queue import queue_path

if TYPE_CHECKING:
    from dan.buildq.dependencies import Ports

BUILD_NICE = 15
BUILD_NAMES = re.compile(
    r"swift-frontend|swift-build|swift-test|swift-package|swift-driver|swiftpm|/pm$|rustc|cargo|clang|ld$|cc1")


def throttle(ports: Ports, *, cores: int, load: float) -> list[int]:
    if load < cores:
        return []
    queue = queue_path(ports.env, ports.expand, lambda: ports.root)
    ports.files.ensure_folder(queue)
    token = ports.files.lock(queue / "throttle.lock", timeout=0)
    if token is None:
        return []
    try:
        guard = PsGuard(ports.proc, ports.files, queue / "ps-survivor-throttle.pid")
        try:
            listing = guard.run(["ps", "-axo", "pid=,ni=,uid=,comm="], timeout=PS_TIMEOUT_S)
        except ProcessError:
            return []
        if listing.returncode:
            return []
        return [pid for pid in _targets(listing.text(), ports.uid) if _renice(ports, pid)]
    finally:
        ports.files.unlock(token)


def _targets(listing: str, own_uid: int) -> list[int]:
    found = []
    for line in listing.splitlines():
        try:
            pid, nice, uid, comm = line.split(maxsplit=3)
            if int(uid) == own_uid and int(nice) < BUILD_NICE and BUILD_NAMES.search(comm.rstrip()):
                found.append(int(pid))
        except ValueError:
            continue
    return found


def _renice(ports: Ports, pid: int) -> bool:
    try:
        ports.proc.run(["renice", "-n", str(BUILD_NICE), "-p", str(pid)], timeout=PS_TIMEOUT_S)
    except ProcessError:
        return False
    return True
