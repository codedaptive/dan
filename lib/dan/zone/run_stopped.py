from collections.abc import Callable

from dan.paths.env_name import env_name
from dan.zone.job_is_fallback_claim import job_is_fallback_claim
from dan.zone.ports import Ports
from dan.zone.read_job import read_job


def run_stopped(ports: Ports) -> Callable[[], bool] | None:
    ticket = ports.env.get(env_name("CODETEAM_BUILDQ_TICKET"))
    if not ticket:
        return None
    queue = ports.queue
    if not job_is_fallback_claim(queue, read_job(queue, ticket, ports=ports), ports=ports):
        return None

    def stopped() -> bool:
        return (read_job(queue, ticket, ports=ports) or {}).get("stopped") is not None

    return stopped
