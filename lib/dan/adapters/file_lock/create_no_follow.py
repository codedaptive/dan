import os
from collections.abc import Callable

from dan.model.files import FilePath

CREATE_NEW = 1
OPEN_EXISTING = 3
_GENERIC_READ = 0x80000000
_GENERIC_READ_WRITE = 0xC0000000
_FILE_SHARE_READ_WRITE = 0x00000003
_FILE_FLAG_OPEN_REPARSE_POINT = 0x00200000
_FILE_ATTRIBUTE_NORMAL = 0x00000080


def create_no_follow(create: Callable[[str, int, int, int, int], int],
                     open_osfhandle: Callable[[int, int], int], close: Callable[[int], None],
                     path: FilePath, flags: int, disposition: int) -> int:
    handle = create(os.fspath(path), _GENERIC_READ_WRITE if flags & os.O_RDWR else _GENERIC_READ,
                    _FILE_SHARE_READ_WRITE, disposition, _FILE_FLAG_OPEN_REPARSE_POINT | _FILE_ATTRIBUTE_NORMAL)
    try:
        return open_osfhandle(
            handle, (flags & os.O_RDWR) | getattr(os, "O_BINARY", 0) | getattr(os, "O_NOINHERIT", 0))
    except BaseException:
        close(handle)
        raise
