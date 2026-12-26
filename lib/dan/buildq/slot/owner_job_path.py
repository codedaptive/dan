from pathlib import Path

from dan.buildq.slot.held_ticket_ports import HeldTicketPorts
from dan.paths.queue import queue_path


def owner_job_path(ports: HeldTicketPorts, ticket: str) -> Path:
    return queue_path(ports.env, ports.expand, lambda: ports.root) / f"{ticket}.json"
