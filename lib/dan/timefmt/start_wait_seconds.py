from dan.model.env_name import env_name
from dan.timefmt.env_seconds import env_seconds


def start_wait_seconds(env) -> float:
    return env_seconds(env_name("CODETEAM_BUILDQ_START_WAIT"), 10, env=env)
