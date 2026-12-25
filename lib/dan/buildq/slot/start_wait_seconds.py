from dan.paths.env_name import env_name
from dan.timefmt.env_seconds import env_seconds


def start_wait_seconds(env) -> float:
    """How long a started runner has to come alive, in seconds: CODETEAM_BUILDQ_START_WAIT, else 10. Raises ValueError
    when it is not a number."""
    return env_seconds(env_name("CODETEAM_BUILDQ_START_WAIT"), 10, env=env)
