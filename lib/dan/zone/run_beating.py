"""Judge the queue runner from its lock and heartbeat."""


def run_beating(held: bool, age: float | None, stale: float) -> bool:
    """True when a runner holds the queue lock and its heartbeat is within STALE seconds."""
    return held and age is not None and age <= stale
