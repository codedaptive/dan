import os
from contextlib import ExitStack


def write_report_file(root, name, filename, data: bytes) -> None:
    with ExitStack() as stack:
        directory = None
        for depth, part in enumerate((root, "design", name, "ledger", "reports")):
            directory = _open_folder(part, directory, create=depth > 2)
            stack.callback(os.close, directory)
        fd = os.open(filename, os.O_RDWR | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600, dir_fd=directory)
        try:
            with os.fdopen(fd, "w+b") as stream:
                stream.write(data)
                stream.flush()
                os.fsync(stream.fileno())
                stream.seek(0)
                if stream.read() != data:
                    raise OSError("Report verification failed")
        except OSError:
            os.unlink(filename, dir_fd=directory)
            raise


def _open_folder(part, directory, create):
    flags = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
    try:
        return os.open(part, flags, dir_fd=directory)
    except FileNotFoundError:
        if not create:
            raise
        os.mkdir(part, dir_fd=directory)
        return os.open(part, flags, dir_fd=directory)
