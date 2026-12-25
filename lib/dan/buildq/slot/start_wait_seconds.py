from dan.paths.env_name import env_name
from dan.timefmt.env_seconds import env_seconds


def start_wait_seconds(env) -> float:
    """How long a client waits for a runner it started, for a running job to record its pid, or for a twin whose runner
    is gone: CODETEAM_BUILDQ_START_WAIT, else 10. Raises ValueError when it is not a number."""
    return env_seconds(env_name("CODETEAM_BUILDQ_START_WAIT"), 10, env=env)
