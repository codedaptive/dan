from pathlib import Path

from dan.buildq.read_json import read_json
from dan.buildq.slot.held_ticket_ports import HeldTicketPorts
from dan.buildq.slot.runner_alive import runner_alive
from dan.model.errors import ProcessError
from dan.model.job_alive import job_alive
from dan.paths.env_name import env_name
from dan.paths.queue import queue_path
from dan.timefmt.start_wait_seconds import start_wait_seconds


def _ancestor_holds(ports: HeldTicketPorts, owners: dict[int, str]) -> str | None:
    try:
        ancestors = ports.proc.ancestors(ports.pid)
    except ProcessError:
        return None
    return next((owners[pid] for pid in ancestors if pid in owners), None)


def _job_past_spawn(ports: HeldTicketPorts, queue: Path, ticket: str) -> object:
    until = None
    while True:
        job = read_json(ports.files, queue / f"{ticket}.json")
        if (not isinstance(job, dict) or job.get("state") != "running" or job.get("pid") is not None
                or job.get("kind") == "slot"):
            return job
        if not runner_alive(ports, queue):
            return None
        if until is None:
            until = ports.clock.now() + start_wait_seconds(ports.env)
        elif ports.clock.now() >= until:
            return None
        ports.clock.sleep(0.02)


def held_ticket(ports: HeldTicketPorts) -> str | None:
    owners: dict[int, str] = {}
    for marker in (env_name("CODETEAM_BUILDQ_TICKET"), env_name("CODETEAM_SLOT_TICKET")):
        ticket = ports.env.get(marker)
        if not ticket or Path(ticket).name != ticket:
            continue
        queue = queue_path(ports.env, ports.expand, lambda: ports.root)
        job = _job_past_spawn(ports, queue, ticket)
        if not isinstance(job, dict) or job.get("state") != "running":
            continue
        pid = job.get("pid")
        if isinstance(pid, int) and job_alive(job, ports.proc.pid_alive):
            if pid == ports.pid:
                return ticket
            owners.setdefault(pid, ticket)
    return _ancestor_holds(ports, owners) if owners else None
