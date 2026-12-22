from dan.buildq.runner.constants import JIN_REPEATS


def jin_rerun(rc: int, repeats: int) -> str:
    """What the runner does with a ccjin run job that ended exit 4 or 5 after `repeats` reruns: "repeat" it in place
    (exit 5), "requeue" it at the front (exit 4), or "settle" it once JIN_REPEATS reruns are spent."""
    if repeats >= JIN_REPEATS:
        return "settle"
    return "repeat" if rc == 5 else "requeue"
