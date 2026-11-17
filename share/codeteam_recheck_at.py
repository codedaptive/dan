"""Run one Stage 5 recheck in the itest tree under its lock (rule 13, Bob 2026-11-17; D553, creator #4628).

Rule 13 batches integration runs into the one land/itest checkout; the recheck runner holds its lock
(codeteam_itest_lock) so no other holder moves that tree under its running steps. The checkout and the steps run inside the lock; everything after them
(findings, the slow-tests report, completion) takes the landing tool's other locks, so this lock is released first
and never held while waiting for those.
"""

from collections.abc import Callable
from contextlib import AbstractContextManager
from pathlib import Path


def recheck_at(lock: AbstractContextManager, checkout: Callable[[], Path], run: Callable[[Path], dict],
               failure: type[Exception], failed: Callable[[Exception], dict]) -> dict:
    """Inside lock: run(checkout()); when checkout raises failure, failed(that exception) instead."""
    with lock:
        try:
            tree = checkout()
        except failure as ex:
            return failed(ex)
        return run(tree)
