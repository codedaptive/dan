import errno
import os
import stat
from collections.abc import Callable

from dan.model.files import FilePath


def lock_entry(lstat: Callable[[FilePath], os.stat_result], path: FilePath) -> os.stat_result:
    entry = lstat(path)
    if stat.S_ISLNK(entry.st_mode):
        raise OSError(errno.ELOOP, os.strerror(errno.ELOOP))
    return entry
