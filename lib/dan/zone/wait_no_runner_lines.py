"""The WAITING lines of a job no runner will take."""


def wait_no_runner_lines(ticket: str, why: str) -> str:
    """Why no runner takes the job, then the command to wait on it again."""
    return f"WAITING: {why}\nWAITING: zone-tool job wait {ticket}\n"
