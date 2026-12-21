from pathlib import Path

from dan.buildq.dependencies import SlotPorts
from dan.buildq.read_json import read_json
from dan.model.errors import ProcessError
from dan.paths.queue import queue_path


def _ancestor_holds(ports: SlotPorts, owners: set[int]) -> bool:
    try:
        result = ports.proc.run(["ps", "-A", "-o", "pid=,ppid="])
        if result.returncode:
            return False
        parents = {}
        for line in result.text().splitlines():
            child, parent = map(int, line.split())
            parents[child] = parent
    except (ProcessError, ValueError):
        return False

    pid = ports.pid
    while pid > 1:
        if pid in owners:
            return True
        pid = parents.pop(pid, 0)
    return False


def held_ticket(ports: SlotPorts) -> bool:
    owners = set()
    for marker in ("CODETEAM_BUILDQ_TICKET", "CODETEAM_SLOT_TICKET"):
        ticket = ports.env.get(marker)
        if not ticket or Path(ticket).name != ticket:
            continue
        queue = queue_path(ports.env, ports.expand, lambda: ports.root)
        job = read_json(ports.files, queue / f"{ticket}.json")
        if not isinstance(job, dict) or job.get("state") != "running":
            continue
        pid = job.get("pid")
        if pid in (None, ports.pid):
            return True
        if isinstance(pid, int):
            owners.add(pid)
    return bool(owners) and _ancestor_holds(ports, owners)
