import os

from buildq.runner.num import num


def tick_seconds() -> float:
    """The runner's tick in seconds: CODETEAM_BUILDQ_TICK as a finite number, else 1."""
    return num(os.environ.get("CODETEAM_BUILDQ_TICK"), 1.0)
