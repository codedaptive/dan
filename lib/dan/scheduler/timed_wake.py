from typing import Literal


def timed_wake(period: object, rec: dict, now: float, waiting: bool) -> Literal["invalid", "stamp", "send"] | None:
    if type(period) is not int or period <= 0:
        return "invalid"
    last = rec.get("timed_wake_at")
    if last is None:
        return "stamp"
    if not waiting and now - last >= period * 60:
        return "send"
    return None
