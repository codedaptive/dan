from types import TracebackType

from dan.model.errors import FileError
from dan.model.files import FilePath


class caller_named:
    def __init__(self, path: FilePath) -> None:
        self.path = path

    def __enter__(self) -> None:
        pass

    def __exit__(self, kind: type[BaseException] | None, error: BaseException | None,
                 traceback: TracebackType | None) -> None:
        if isinstance(error, FileError):
            cause = OSError(error.errno, error.strerror, str(self.path))
            raise FileError(error.errno, error.strerror, str(self.path)) from cause
