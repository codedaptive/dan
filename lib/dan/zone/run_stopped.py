from collections.abc import Callable

from dan.paths.env_name import env_name
from dan.zone.ports import Ports
from dan.zone.read_job import read_job


def run_stopped(ports: Ports) -> Callable[[], bool] | None:
    ticket = ports.env.get(env_name("CODETEAM_BUILDQ_TICKET"))
    if not ticket:
        return None
    queue = ports.queue
    if (read_job(queue, ticket, ports=ports) or {}).get("fallback") is not True:
        return None

    def stopped() -> bool:
        return (read_job(queue, ticket, ports=ports) or {}).get("stopped") is not None

    return stopped
