from dan.buildq.runner.constants import JIN_REQUEUES


def jin_rerun(rc: int, repeats: int, repeated: bool) -> str:
    """What the runner does with a ccjin run job that ended exit 4 or 5: exit 5 is "repeat" in place once, then "settle"
    when `repeated`; exit 4 is "requeue" at the front while `repeats` is under JIN_REQUEUES, then "settle"."""
    if rc == 5:
        return "settle" if repeated else "repeat"
    return "requeue" if repeats < JIN_REQUEUES else "settle"
