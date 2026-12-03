from __future__ import annotations


class LockStall(Exception):
    """A job file write could not take Q/.lock: the write did not happen. `ticket` is the job being written. The
    message says why: the wait gave up after `seconds`, or, with `cause`, the error that kept the lock from being
    taken. Every message names Q/.lock."""

    def __init__(self, ticket: str, seconds: float, cause: Exception | None = None):
        super().__init__(f"gave up waiting {seconds:g} s for Q/.lock to write job {ticket}" if cause is None
                         else f"could not take Q/.lock to write job {ticket}: {cause}")
        self.ticket = ticket
