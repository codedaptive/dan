import json
from collections.abc import Mapping
from pathlib import Path

from dan.paths.pid_started import pid_started
from dan.paths.runs_under import runs_under
from dan.paths.ticket_env import TicketEnv


def held_ticket(env: Mapping[str, str], q: Path, files, proc, pid: int, read_table) -> dict | None:
    ticket = env.get(TicketEnv.TICKET) or env.get(TicketEnv.RUNNER_TICKET)
    if not ticket or Path(ticket).name != ticket:
        return None
    try:
        job = json.loads(files.read_text(q / f"{ticket}.json"))
    except (OSError, ValueError):
        return None
    if not isinstance(job, dict) or job.get("state") != "running":
        return None
    started = pid_started(job)
    if started is None:
        return None
    holder = job.get("pid")
    if runs_under(read_table, pid, holder) and proc.pid_alive(holder, started=started):
        return job
    return None
