"""Record the holder of an already locked file until the context exits."""

import json
import os
import shlex
import sys
import time
from collections.abc import Iterator
from contextlib import contextmanager

__all__ = ["codeteam_jj_lock_holder"]


@contextmanager
def codeteam_jj_lock_holder(fd: int) -> Iterator[None]:
    os.ftruncate(fd, 0)
    try:
        record = (json.dumps({
            "pid": os.getpid(),
            "command": shlex.join(sys.argv),
            "since": int(time.time()),
        }) + "\n").encode()
        if os.pwrite(fd, record, 0) != len(record):
            raise OSError("Incomplete lock holder record")
        yield
    finally:
        os.ftruncate(fd, 0)
