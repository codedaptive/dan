# queued_seconds: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def queued_seconds(text: str) -> int | None:
    """How long a step's zone-tool jobs waited in the build queue, summed, from the line each prints just before its
    summary; None when the step ran no queue job. A step's recorded seconds include this wait (#4212)."""
    waits = QUEUED.findall(text)
    return sum(int(wait) for wait in waits) if waits else None
