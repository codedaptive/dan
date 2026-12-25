"""The record change due when the messages sent to a seat include its timed wake."""


def timed_wake_sent(record: dict, mids: list[int], at: float) -> dict:
    return {"timed_wake_at": at} if record.get("timed_wake_mid") in mids else {}
