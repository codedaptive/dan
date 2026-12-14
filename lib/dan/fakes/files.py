"""In-memory records. The namespace and the locked inodes have independent lifetimes."""
import errno
import os
import threading
from dataclasses import dataclass
from itertools import count
from pathlib import Path

from dan.fakes.clock import FakeClock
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


@dataclass
class _Record:
    inode: int
    mtime_ns: int
    mode: int
    data: bytes = b""
    locked: bool = False


def _error(code: int, path: FilePath) -> FileError:
    return FileError(code, os.strerror(code), str(path))


def _path(path: FilePath) -> Path:
    return Path(os.path.normpath(path))


class FakeFiles:
    def __init__(self, *folders: FilePath, clock: FakeClock, umask: int = 0o022):
        self.clock = clock
        self.umask = umask
        self._scratch: set[Path] = set()
        self._ids = count(1)
        self._files: dict[Path, _Record] = {}
        self._folders: dict[Path, _Record] = {}
        self._held: dict[int, tuple[_Record, bool]] = {}
        self._changed = threading.Condition()
        for folder in (".", "/", *folders):
            name = _path(folder)
            for parent in (*name.parents, name):
                self._folders[parent] = self._new(0o777 & ~umask)

    def _new(self, mode: int, data: bytes = b"") -> _Record:
        return _Record(next(self._ids), self.clock.now_ns(), mode, data)

    def _check(self, name: Path) -> None:
        if name in self._folders:
            raise _error(errno.EISDIR, name)
        if name.parent not in self._folders:
            code = errno.ENOTDIR if any(p in self._files for p in name.parents) else errno.ENOENT
            raise _error(code, name)

    def _file(self, name: Path, mode: int | None = None) -> _Record:
        self._check(name)
        if name not in self._files:
            if mode is None:
                raise _error(errno.ENOENT, name)
            self._files[name] = self._new(mode & ~self.umask)
            self._touch(name.parent)
        return self._files[name]

    def _touch(self, parent: Path) -> None:
        self._folders[parent].mtime_ns = self.clock.now_ns()

    def read_bytes(self, path: FilePath, *, offset: int = 0, limit: int | None = None) -> bytes:
        check_range(path, offset, limit)
        data = self._file(_path(path)).data
        return data[offset:] if limit is None else data[offset:offset + limit]

    def read_text(self, path: FilePath, *, errors: Decoding = "strict") -> str:
        return record_text(self._file(_path(path)).data, errors)

    def read_manifest(self, path: FilePath, *, binary: bool = False) -> Team:
        return manifest_data(self._file(_path(path)).data, binary=binary)

    def write_atomic(self, path: FilePath, data: str | bytes, *, mode: int = 0o666,
                     durable: bool = False, preserve_mode: bool = False) -> None:
        name = _path(path)
        self._check(name)
        if preserve_mode:
            mode = self._files[name].mode if name in self._files else 0o644
        else:
            mode &= ~self.umask
        self._files[name] = self._new(mode, record_bytes(data))
        self._touch(name.parent)

    def move_atomic(self, source: FilePath, target: FilePath) -> None:
        old, new = _path(source), _path(target)
        self._file(old)
        self._check(new)
        self._files[new] = self._files.pop(old)
        self._touch(old.parent)
        self._touch(new.parent)

    def append(self, path: FilePath, data: str | bytes, *, mode: int = 0o666) -> None:
        payload = record_bytes(data)
        with self._changed:
            record = self._file(_path(path), mode)
            record.data += payload
            if payload:
                record.mtime_ns = self.clock.now_ns()

    def ensure_folder(self, path, *, private=False):
        folder = _path(path)
        for parent in (*reversed(folder.parents), folder):
            if parent in self._files:
                raise _error(errno.EEXIST if parent == folder else errno.ENOTDIR, parent)
            if parent not in self._folders:
                self._folders[parent] = self._new(0o777 & ~self.umask)
        if private:
            self._folders[folder].mode = 0o700

    def temporary_folder(self):
        while self.exists(folder := Path(f"/tmp/dan-{next(self._ids)}")):
            pass
        self.ensure_folder(folder, private=True)
        self._scratch.add(folder)
        return str(folder)

    def discard_folder(self, path):
        folder = _path(path)
        if folder not in self._scratch:
            raise _error(errno.EINVAL, path)
        for entries in (self._files, self._folders):
            for name in list(entries):
                if name.is_relative_to(folder):
                    del entries[name]
        self._scratch.remove(folder)

    def copy_metadata_and_bytes(self, source, target):
        record = self._file(_path(source))
        self.write_atomic(target, record.data)
        copied = self._file(_path(target))
        copied.mode, copied.mtime_ns = record.mode, record.mtime_ns

    def list_folder(self, path: FilePath) -> list[str]:
        folder = _path(path)
        if folder not in self._folders:
            self._file(folder)
            raise _error(errno.ENOTDIR, folder)
        return sorted(p.name for p in self._files.keys() | self._folders.keys() if p.parent == folder and p != folder)

    def info(self, path: FilePath) -> FileInfo:
        name = _path(path)
        entry = self._folders.get(name) or self._file(name)
        return FileInfo(len(entry.data), entry.mtime_ns, entry.inode, entry.mode, name in self._folders, name in self._files)

    def exists(self, path: FilePath) -> bool:
        name = _path(path)
        return name in self._files or name in self._folders

    def remove(self, path: FilePath, *, missing_ok: bool = False) -> None:
        name = _path(path)
        if missing_ok and not self.exists(name) and not any(p in self._files for p in name.parents):
            return
        self._file(name)
        del self._files[name]
        self._touch(name.parent)

    def lock(self, path: FilePath, *, timeout: float | None = None, create: bool = True,
             mode: int = 0o600) -> int | None:
        if timeout is not None:
            timeout = duration(max(timeout, 0))
        with self._changed:
            record = self._file(_path(path), mode if create else None)
            if record.locked and timeout != 0:
                self.clock.advance_until(timeout, lambda: not record.locked)
            if timeout is None:
                self._changed.wait_for(lambda: not record.locked)
            elif record.locked:
                return None
            record.locked = True
            token = next(self._ids)
            self._held[token] = record, create
            return token

    def write_locked(self, token: int, data: str | bytes) -> None:
        with self._changed:
            if token not in self._held or not self._held[token][1]:
                raise _error(errno.EBADF, f"lock {token}")
            record, _ = self._held[token]
            record.data = record_bytes(data)
            record.mtime_ns = self.clock.now_ns()

    def unlock(self, token: int) -> None:
        with self._changed:
            if token not in self._held:
                raise _error(errno.EBADF, f"lock {token}")
            record, _ = self._held.pop(token)
            record.locked = False
            self._changed.notify_all()
