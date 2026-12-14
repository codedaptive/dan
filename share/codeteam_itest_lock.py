"""The lock on the landing tool's one itest tree (rule 13, Bob 2026-11-17; D553, creator #4628).

Rule 13 batches integration runs into one land/itest checkout. Whoever checks that tree out and runs steps in it
(the Stage 5 recheck runner through `recheck_at`, and queue-run's Stage 2 integration step) holds this lock for that whole span, so no other holder moves the tree
under its running tests.
"""

from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

LOCK_FILE = "itest.lock"        # in the team's land/ folder; wo-cut's warm_itest tries the same file


@contextmanager
def itest_lock(folder: Path, *, files, wait=True) -> Iterator[bool | None]:
    """Stage 2 and 5 wait for the tree. A warm clone only tries once."""
    token = files.lock(Path(folder) / LOCK_FILE, timeout=None if wait else 0, mode=0o666)
    try:
        yield None if wait else token is not None
    finally:
        if token is not None:
            files.unlock(token)
