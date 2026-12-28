"""Local records. Use a sibling temporary file for publication and a platform file lock for exclusion."""
from __future__ import annotations

import errno
import os
import stat
from _thread import allocate_lock
from itertools import count
from pathlib import Path
from typing import TYPE_CHECKING

from dan.adapters.file_lock.create_no_follow import CREATE_NEW, OPEN_EXISTING
from dan.adapters.file_lock.flock_lock import FlockLock
from dan.adapters.file_lock.kernel32_close_handle import kernel32_close_handle
from dan.adapters.file_lock.kernel32_create_file import kernel32_create_file
from dan.adapters.file_lock.lock_entry import lock_entry
from dan.adapters.file_lock.msvcrt_lock import MsvcrtLock
from dan.adapters.file_lock.windows_no_follow import windows_no_follow
from dan.model.clock import duration
from dan.model.encoding import record_bytes
from dan.model.errors import FileError, TextError
from dan.model.files import Decoding, FileInfo, FilePath

if TYPE_CHECKING:
    from collections.abc import Iterator

    from dan.model.team import Team


_BINARY = getattr(os, "O_BINARY", 0)


class _file_errors:
    """Translate file and path failures without importing the generator context manager."""

    def __init__(self, path: FilePath):
        self.path = path

    def __enter__(self):
        return self

    def __exit__(self, kind, error, traceback):
        if isinstance(error, OSError):
            raise FileError(error.errno, error.strerror, str(self.path)) from error
        if isinstance(error, ValueError) and not isinstance(error, TextError):
            raise FileError(errno.EINVAL, str(error), str(self.path)) from error


def _open_lock(path, create, mode, follow, create_new, open_existing):
    flags = (os.O_RDWR | os.O_CREAT if create else os.O_RDONLY) | _BINARY
    if follow:
        return os.open(path, flags, mode)
    entry = fd = None
    if create:
        try:
            os.lstat(path)
        except FileNotFoundError:
            try:
                fd = create_new(path, flags, mode)
            except FileExistsError:
                pass
    if fd is None:
        entry = lock_entry(os.lstat, path)
        fd = open_existing(path, flags & ~os.O_CREAT, mode)
    try:
        if not os.path.samestat(lock_entry(lambda _: os.fstat(fd), path), entry or lock_entry(os.lstat, path)):
            raise OSError(errno.EAGAIN, "Lock file changed while opening")
        return fd
    except BaseException:
        os.close(fd)
        raise


def _platform_locking():
    try:
        import fcntl
    except ImportError:
        import msvcrt
        return (MsvcrtLock(msvcrt, os.lseek),
                windows_no_follow(kernel32_create_file, kernel32_close_handle, msvcrt, CREATE_NEW),
                windows_no_follow(kernel32_create_file, kernel32_close_handle, msvcrt, OPEN_EXISTING))
    return (FlockLock(fcntl), lambda path, flags, mode: os.open(path, flags | os.O_EXCL, mode),
            lambda path, flags, mode: os.open(path, flags))


class LocalFiles:
    def __init__(self):
        self._scratch: set[Path] = set()
        self._tokens = count(1)
        self._held: dict[int, int] = {}
        self._mutex = allocate_lock()
        self._lock, self._create_new, self._open_existing = _platform_locking()
        self._abandoned: dict[tuple[int, int], list[_Waiter]] = {}

    def expanduser(self, value: str, *, strict: bool = False) -> str:
        return str(Path(value).expanduser()) if strict else os.path.expanduser(value)

    def realpath(self, path):
        return os.path.realpath(path)

    def expand_home(self, path, home):
        from dan.paths.home import expand_home
        return expand_home(os.fspath(path), home, lambda user: os.path.expanduser("~" + user))

    def symlink(self, path, target):
        with _file_errors(path):
            Path(path).symlink_to(target)

    def link_target(self, path):
        return os.readlink(path)

    def link_mode(self, path):
        return os.lstat(path).st_mode

    def same_file(self, left, right):
        return os.path.samefile(left, right)

    def glob(self, folder=None, pattern=None, *, root_dir=None):
        if folder is not None and pattern is not None:
            with _file_errors(folder):
                return list(Path(folder).glob(pattern))
        import glob
        return glob.glob(folder if pattern is None else pattern, root_dir=root_dir)

    def walk(self, path):
        return os.walk(path)

    def write(self, path, data):
        with _file_errors(path), open(path, "wb") as stream:
            stream.write(record_bytes(data))

    def lock_descriptor(self, token):
        return self._held[token]

    def read_bytes(self, path: FilePath, *, offset: int = 0, limit: int | None = None) -> bytes:
        from dan.model.files import check_range
        check_range(path, offset, limit)
        with _file_errors(path), open(path, "rb") as stream:
            if offset:
                stream.seek(offset)
            return stream.read(limit)

    def read_text(self, path: FilePath, *, errors: Decoding = "strict") -> str:
        from dan.model.files import record_text
        return record_text(self.read_bytes(path), errors)

    def binary_lines(self, path):
        with _file_errors(path), open(path, "rb") as stream:
            yield from stream

    def touch(self, path):
        with _file_errors(path):
            Path(path).touch()

    def is_dir(self, path):
        return Path(path).is_dir()

    def lines(self, path: FilePath, *, errors: Decoding = "strict") -> Iterator[str]:
        """Iterate UTF-8 records with universal newlines, preserving each line ending."""
        with _file_errors(path), open(path, encoding="utf-8", errors=errors) as stream:
            try:
                yield from stream
            except UnicodeDecodeError as error:
                raise TextError(str(error)) from error

    def read_manifest(self, path: FilePath, *, binary: bool = False) -> Team:
        from dan.manifest.reader import manifest_data
        return manifest_data(self.read_bytes(path), binary=binary)

    def write_text(self, path: FilePath, text: str, *, mode: int | None = None) -> None:
        payload = record_bytes(text)
        with _file_errors(path), open(path, "wb") as stream:
            stream.write(payload)
            if mode is not None:
                os.fchmod(stream.fileno(), mode)

    def write_atomic(self, path: FilePath, data: str | bytes, *, mode: int = 0o666,
                     durable: bool = False, preserve_mode: bool = False) -> None:
        import secrets
        payload = record_bytes(data)
        with _file_errors(path):
            target = Path(path)
            if preserve_mode:
                target = target.resolve()
                mode = stat.S_IMODE(target.stat().st_mode) if target.exists() else 0o644
            temp = target.with_name(f".dan-{secrets.token_hex(12)}.tmp")
            flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL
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

    def append(self, path: FilePath, data: str | bytes, *, mode: int = 0o666, locked: bool = False) -> None:
        payload = data if isinstance(data, bytes) else record_bytes(data)
        with _file_errors(path):
            fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_APPEND | _BINARY, mode)
            with open(fd, "ab") as stream:
                taken = False
                if locked:
                    try:
                        self._lock.take(fd, wait=True)
                        taken = True
                    except OSError:
                        pass
                try:
                    stream.write(payload)
                    stream.flush()
                finally:
                    if taken:
                        self._lock.release(fd)

    def ensure_folder(self, path, *, private=False):
        with _file_errors(path):
            os.makedirs(path, exist_ok=True, mode=0o700 if private else 0o777)
            if private:
                os.chmod(path, 0o700)

    def temporary_folder(self, *, parent=None, prefix=None):
        import tempfile
        with _file_errors("temporary folder"):
            folder = tempfile.mkdtemp(dir=parent, prefix=prefix)
            self._scratch.add(Path(folder))
            return folder

    def discard_folder(self, path):
        folder = Path(path)
        if folder not in self._scratch:
            raise FileError(errno.EINVAL, "Not a temporary folder", str(path))
        self.remove_tree(folder)
        self._scratch.remove(folder)

    def copy_metadata_and_bytes(self, source, target, *, follow_symlinks=True):
        import shutil
        with _file_errors(source):
            shutil.copy2(source, target, follow_symlinks=follow_symlinks)

    def entries(self, path: FilePath) -> list[Path]:
        with _file_errors(path):
            return list(Path(path).iterdir())

    def list_folder(self, path: FilePath) -> list[str]:
        with _file_errors(path):
            return sorted(os.listdir(path))

    def info(self, path: FilePath, *, follow: bool = True) -> FileInfo:
        with _file_errors(path):
            info = os.stat(path, follow_symlinks=follow)
            return FileInfo(info.st_size, info.st_mtime_ns, info.st_ino,
                            stat.S_IMODE(info.st_mode), stat.S_ISDIR(info.st_mode), stat.S_ISREG(info.st_mode), info.st_atime_ns,
                            getattr(info, "st_birthtime", info.st_ctime))

    def set_times_ns(self, path, atime, mtime):
        with _file_errors(path):
            os.utime(path, ns=(atime, mtime), follow_symlinks=False)

    def resolve(self, path: FilePath) -> Path:
        with _file_errors(path):
            resolved = os.path.realpath(path)
            try:
                os.stat(resolved)
            except OSError as error:
                if error.errno == errno.ELOOP:
                    raise
            return Path(resolved)

    def is_link(self, path):
        return Path(path).is_symlink()

    def walk_files(self, folder):
        with _file_errors(folder):
            return [Path(root) / name for root, _, names in os.walk(folder) for name in names]

    def clone_tree(self, source, target):
        import ctypes
        import shutil

        try:
            clone = ctypes.CDLL(None, use_errno=True).clonefile
        except (AttributeError, OSError):
            return False
        if not self.is_dir(source) or os.path.lexists(target):
            return False
        if clone(os.fsencode(source), os.fsencode(target), 0) == 0:
            return True
        if ctypes.get_errno() != errno.EEXIST:
            shutil.rmtree(target, ignore_errors=True)
        return False

    def remove_tree(self, folder):
        import shutil
        with _file_errors(folder):
            shutil.rmtree(folder)

    def chmod(self, path, mode):
        with _file_errors(path):
            os.chmod(path, mode)

    def executable(self, path):
        return Path(path).is_file() and os.access(path, os.X_OK)

    def exists(self, path: FilePath) -> bool:
        return os.path.exists(path)

    def remove(self, path: FilePath, *, missing_ok: bool = False) -> None:
        with _file_errors(path):
            try:
                os.unlink(path)
            except FileNotFoundError:
                if not missing_ok:
                    raise

    def lock(self, path: FilePath, *, timeout: float | None = None, create: bool = True,
             mode: int = 0o600, follow: bool = True, truncate: bool = False) -> int | None:
        if timeout is not None:
            timeout = duration(max(timeout, 0))
        if truncate and (not create or not follow):
            raise ValueError("truncate requires a writable, following lock")
        with _file_errors(path):
            if truncate:
                fd = os.open(path, os.O_CREAT | os.O_WRONLY | os.O_TRUNC | _BINARY, mode)
            else:
                fd = _open_lock(path, create, mode, follow, self._create_new, self._open_existing)
            try:
                self._lock.take(fd, wait=timeout is None)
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
        import threading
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
                    self._drop(waiter.fd)
        if not granted:
            return None
        if waiter.error is not None:
            raise waiter.error
        return waiter.fd

    def _take(self, key, waiter):
        try:
            self._lock.take(waiter.fd, wait=True)
        except OSError as error:
            waiter.error = error
        with self._mutex:
            waiting = self._abandoned.get(key, [])
            abandoned = waiter in waiting
            if abandoned:
                waiting.remove(waiter)
                if not waiting:
                    del self._abandoned[key]
            if waiter.error is not None:
                os.close(waiter.fd)
            elif abandoned:
                self._drop(waiter.fd)
            waiter.done.set()

    def write_locked(self, token: int, data: str | bytes) -> None:
        payload = record_bytes(data)
        with _file_errors(f"lock {token}"), self._mutex:
            fd = self._held.get(token, -1)
            os.ftruncate(fd, 0)
            os.lseek(fd, 0, os.SEEK_SET)
            if os.write(fd, payload) != len(payload):
                raise OSError(errno.EIO, "Incomplete lock holder record")

    def unlock(self, token: int) -> None:
        with _file_errors(f"lock {token}"), self._mutex:
            self._drop(self._held.pop(token, -1))

    def _drop(self, fd: int) -> None:
        try:
            self._lock.release(fd)
        finally:
            os.close(fd)


class _Waiter:
    def __init__(self, fd: int):
        self.fd = fd
        import threading
        self.done = threading.Event()
        self.error: OSError | None = None
