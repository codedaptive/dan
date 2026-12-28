from collections.abc import Callable
from types import ModuleType

from dan.adapters.file_lock.create_no_follow import create_no_follow
from dan.model.files import FilePath


def windows_create_new(create: Callable[[str, int, int, int, int], int], close: Callable[[int], None],
                       msvcrt: ModuleType) -> Callable[[FilePath, int, int], int]:
    return lambda path, flags, mode: create_no_follow(
        create, lambda handle, opened: msvcrt.open_osfhandle(handle, opened), close, path)
