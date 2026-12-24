from collections.abc import Mapping

from dan.paths.held_ticket import held_ticket


def job_held(env: Mapping[str, str], *, ports) -> dict | None:
    return held_ticket(env, ports.queue, ports.files, ports.proc, ports.pid, ports.read_table)
