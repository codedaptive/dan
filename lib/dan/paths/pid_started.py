from dan.paths.run_stamp_slack import RUN_STAMP_SLACK


def pid_started(job: dict) -> float | None:
    if job.get("kind") == "slot":
        return _number(job.get("submitted"))
    if job.get("fallback"):
        return None
    started = _number(job.get("started"))
    return None if started is None else started + RUN_STAMP_SLACK


def _number(stamp: object) -> float | None:
    return stamp if isinstance(stamp, (int, float)) and not isinstance(stamp, bool) else None
