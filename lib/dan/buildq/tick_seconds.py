from dan.paths.env_name import env_name
from dan.policy.num import num


def tick_seconds(env) -> float:
    """The runner's tick in seconds: CODETEAM_BUILDQ_TICK as a finite number, else 1."""
    return num(env.get(env_name("CODETEAM_BUILDQ_TICK")), 1.0)
