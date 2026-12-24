from __future__ import annotations

import json
from collections.abc import Mapping
from pathlib import Path
from typing import TYPE_CHECKING

from dan.buildq.pid_started import pid_started
from dan.buildq.slot.runs_under import runs_under
from dan.buildq.slot.ticket_env import TicketEnv

if TYPE_CHECKING:
    from dan.ports.files import Files
    from dan.ports.proc import Proc


def held_ticket(env: Mapping[str, str], q: Path, files: Files, proc: Proc, pid: int) -> dict | None:
    ticket = env.get(TicketEnv.TICKET) or env.get(TicketEnv.RUNNER_TICKET)
    if not ticket or Path(ticket).name != ticket:
        return None
    try:
        job = json.loads(files.read_text(q / f"{ticket}.json"))
    except (OSError, ValueError):
        return None
    if not isinstance(job, dict) or job.get("state") != "running":
        return None
    holder = job.get("pid")
    if runs_under(proc, pid, holder) and proc.pid_alive(holder, started=pid_started(job)):
        return job
    return None
