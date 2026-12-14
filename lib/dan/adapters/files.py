"""Local records. Use a sibling temporary file for publication and flock for exclusion."""
import errno
import fcntl
import os
import secrets
import shutil
import stat
import tempfile
import threading
from contextlib import contextmanager
from itertools import count
from pathlib import Path

from dan.manifest.reader import manifest_data
from dan.model.clock import duration
from dan.model.errors import FileError
from dan.model.files import (
    Decoding,
    FileInfo,
    FilePath,
    check_range,
    record_bytes,
    record_text,
)
from dan.model.team import Team


@contextmanager
def _file_errors(path: FilePath):
    try:
        yield
    except OSError as error:
        raise FileError(error.errno, error.strerror, str(path)) from error
    except ValueError as error:
        raise FileError(errno.EINVAL, str(error), str(path)) from error


class LocalFiles:
    def __init__(self):
        self._scratch: set[Path] = set()
        self._tokens = count(1)
        self._held: dict[int, int] = {}
        self._mutex = threading.Lock()
        self._abandoned: dict[tuple[int, int], list[_Waiter]] = {}

    def read_bytes(self, path: FilePath, *, offset: int = 0, limit: int | None = None) -> bytes:
        check_range(path, offset, limit)
        with _file_errors(path), open(path, "rb") as stream:
            if offset:
                stream.seek(offset)
            return stream.read(limit)

    def read_text(self, path: FilePath, *, errors: Decoding = "strict") -> str:
        return record_text(self.read_bytes(path), errors)

    def read_manifest(self, path: FilePath, *, binary: bool = False) -> Team:
        return manifest_data(self.read_bytes(path), binary=binary)

    def write_atomic(self, path: FilePath, data: str | bytes, *, mode: int = 0o666,
                     durable: bool = False, preserve_mode: bool = False) -> None:
        payload = record_bytes(data)
        with _file_errors(path):
            target = Path(path)
            if preserve_mode:
                target = target.resolve()
                mode = stat.S_IMODE(target.stat().st_mode) if target.exists() else 0o644
            temp = target.with_name(f".dan-{secrets.token_hex(12)}.tmp")
            flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW
            fd = os.open(temp, flags, mode)
            try:
                with os.fdopen(fd, "wb") as stream:
                    stream.write(payload)
                    if preserve_mode:
                        os.fchmod(fd, mode)
                    if durable:
                        stream.flush()
                        os.fsync(fd)
                os.replace(temp, target)
            except BaseException:
                temp.unlink(missing_ok=True)
                raise

    def move_atomic(self, source: FilePath, target: FilePath) -> None:
        with _file_errors(source):
            os.replace(source, target)

    def append(self, path: FilePath, data: str | bytes, *, mode: int = 0o666) -> None:
        payload = record_bytes(data)
        with _file_errors(path):
            fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_APPEND, mode)
            with os.fdopen(fd, "ab") as stream:
                stream.write(payload)

    def ensure_folder(self, path, *, private=False):
        with _file_errors(path):
            folder = Path(path)
            folder.mkdir(parents=True, exist_ok=True, mode=0o700 if private else 0o777)
            if private:
                folder.chmod(0o700)

    def temporary_folder(self):
        with _file_errors("temporary folder"):
            folder = tempfile.mkdtemp()
            self._scratch.add(Path(folder))
            return folder

    def discard_folder(self, path):
        folder = Path(path)
        if folder not in self._scratch:
            raise FileError(errno.EINVAL, "Not a temporary folder", str(path))
        with _file_errors(path):
            shutil.rmtree(folder)
            self._scratch.remove(folder)

    def copy_metadata_and_bytes(self, source, target):
        with _file_errors(source):
            shutil.copy2(source, target)

    def list_folder(self, path: FilePath) -> list[str]:
        with _file_errors(path):
            return sorted(os.listdir(path))

    def info(self, path: FilePath) -> FileInfo:
        with _file_errors(path):
            info = os.stat(path)
            return FileInfo(info.st_size, info.st_mtime_ns, info.st_ino,
                            stat.S_IMODE(info.st_mode), stat.S_ISDIR(info.st_mode), stat.S_ISREG(info.st_mode))

    def exists(self, path: FilePath) -> bool:
        return Path(path).exists()

    def remove(self, path: FilePath, *, missing_ok: bool = False) -> None:
        with _file_errors(path):
            Path(path).unlink(missing_ok=missing_ok)

    def lock(self, path: FilePath, *, timeout: float | None = None, create: bool = True,
             mode: int = 0o600) -> int | None:
        if timeout is not None:
            timeout = duration(max(timeout, 0))
        flags = os.O_RDWR | os.O_CREAT if create else os.O_RDONLY
        with _file_errors(path):
            fd = os.open(path, flags | os.O_NOFOLLOW, mode)
            try:
                fcntl.flock(fd, fcntl.LOCK_EX | (0 if timeout is None else fcntl.LOCK_NB))
            except BlockingIOError:
                if timeout is None or timeout <= 0:
                    os.close(fd)
                    return None
                fd = self._wait(fd, timeout)
                if fd is None:
                    return None
            except BaseException:
                os.close(fd)
                raise
            token = next(self._tokens)
            self._held[token] = fd
            return token

    def _wait(self, fd: int, timeout: float) -> int | None:
        # A blocking flock joins the kernel's wait queue. Polling can lose every release.
        # Reuse a timed-out waiter on the same inode rather than leaking a thread per tick.
        info = os.fstat(fd)
        key = info.st_dev, info.st_ino
        with self._mutex:
            waiting = self._abandoned.get(key)
            if waiting:
                os.close(fd)
                waiter = waiting.pop()
                if not waiting:
                    del self._abandoned[key]
            else:
                waiter = _Waiter(fd)
                try:
                    threading.Thread(target=self._take, args=(key, waiter), daemon=True).start()
                except RuntimeError as error:
                    os.close(fd)
                    raise OSError(errno.EAGAIN, str(error)) from error
        cancelled = True
        try:
            waiter.done.wait(timeout)
            cancelled = False
        finally:
            with self._mutex:
                granted = waiter.done.is_set()
                if not granted:
                    self._abandoned.setdefault(key, []).append(waiter)
                elif cancelled and waiter.error is None:
                    os.close(waiter.fd)
        if not granted:
            return None
        if waiter.error is not None:
            raise waiter.error
        return waiter.fd

    def _take(self, key, waiter):
        try:
            fcntl.flock(waiter.fd, fcntl.LOCK_EX)
        except OSError as error:
            waiter.error = error
        with self._mutex:
            waiting = self._abandoned.get(key, [])
            abandoned = waiter in waiting
            if abandoned:
                waiting.remove(waiter)
                if not waiting:
                    del self._abandoned[key]
            if abandoned or waiter.error is not None:
                os.close(waiter.fd)
            waiter.done.set()

    def write_locked(self, token: int, data: str | bytes) -> None:
        payload = record_bytes(data)
        with _file_errors(f"lock {token}"), self._mutex:
            fd = self._held.get(token, -1)
            os.ftruncate(fd, 0)
            if os.pwrite(fd, payload, 0) != len(payload):
                raise OSError(errno.EIO, "Incomplete lock holder record")

    def unlock(self, token: int) -> None:
        with _file_errors(f"lock {token}"), self._mutex:
            os.close(self._held.pop(token, -1))


class _Waiter:
    def __init__(self, fd: int):
        self.fd = fd
        self.done = threading.Event()
        self.error: OSError | None = None
