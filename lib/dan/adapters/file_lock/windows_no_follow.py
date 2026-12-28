from collections.abc import Callable
from types import ModuleType

from dan.adapters.file_lock.create_no_follow import create_no_follow
from dan.model.files import FilePath


def windows_no_follow(create: Callable[[str, int, int, int, int], int], close: Callable[[int], None],
                      msvcrt: ModuleType, disposition: int) -> Callable[[FilePath, int, int], int]:
    return lambda path, flags, mode: create_no_follow(
        create, msvcrt.open_osfhandle, close, path, flags, disposition)
