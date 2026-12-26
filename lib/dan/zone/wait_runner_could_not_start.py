"""Start the queue's runner when none holds it."""
from dan.zone.ensure_runner import ensure_runner


def wait_runner_could_not_start(q, held: bool, deadline: float | None, *, ports) -> str | None:
    """None when a runner holds the queue or one came up by the deadline; else why it could not start."""
    if held or not (why := ensure_runner(q, deadline=deadline, ports=ports)):
        return None
    return f"the runner could not start: {why}"
