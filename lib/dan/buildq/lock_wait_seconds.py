import threading

from dan.paths.env_name import env_name
from dan.policy.num import num


def lock_wait_seconds(env) -> float:
    """How long a bounded write waits for Q/.lock before it gives up: CODETEAM_BUILDQ_LOCK_WAIT as a
    finite number, else 1800 (30 minutes), and never more than threading.TIMEOUT_MAX, the longest wait a threading
    Event takes (a larger one raises OverflowError); 0 or a negative value tries once without waiting."""
    return min(num(env.get(env_name("CODETEAM_BUILDQ_LOCK_WAIT")), 1800.0), threading.TIMEOUT_MAX)
