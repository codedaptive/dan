"""In-memory records. The namespace and the locked inodes have independent lifetimes."""
import errno
import os
import threading
from collections.abc import Iterator
from dataclasses import dataclass
from io import StringIO
from itertools import count
from pathlib import Path
from typing import Literal

from dan.fakes.anchor import anchor as _path
from dan.fakes.anchored_links import AnchoredLinks
from dan.fakes.caller_named import caller_named
from dan.fakes.clock import FakeClock
from dan.manifest.reader import manifest_data
from dan.model.clock import duration
from dan.model.errors import FileError
from dan.model.encoding import record_bytes
from dan.model.files import (
    Decoding,
    FileInfo,
    FilePath,
    check_range,
    record_text,
)
from dan.model.team import Team


@dataclass
class _Record:
    inode: int
    mtime_ns: int
    birth_ns: int
    mode: int
    data: bytes = b""
    locked: bool = False
    atime_ns: int | None = None
    kind: Literal["regular", "fifo", "socket"] = "regular"
    holder: int | None = None


def _error(code: int, path: FilePath) -> FileError:
    return FileError(code, os.strerror(code), str(path))


class FakeFiles:
    def __init__(self, *folders: FilePath, clock: FakeClock, umask: int = 0o022, home: Path = Path("/home/user")):
        self.clock = clock
        self.home = home
        self.umask = umask
        self.links = AnchoredLinks()
        self._link_info: dict[Path, _Record] = {}
        self.homes: dict[str, str] = {}
        self.special_modes: dict[Path, int] = {}
        self.read_only: set[Path] = set()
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
        now = self.clock.now_ns()
        return _Record(next(self._ids), now, now, mode, data)

    def _check(self, name: Path) -> None:
        if name in self._folders:
            raise _error(errno.EISDIR, name)
        if name.parent in self.read_only and name not in self._files:
            raise _error(errno.EACCES, name)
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

    def expanduser(self, value: str, *, strict: bool = False) -> str:
        value = self.expand_home(value, str(self.home))
        if strict and value.startswith("~"):
            raise RuntimeError("Could not determine home directory.")
        return str(Path(value)) if strict else value

    def hardlink(self, source, destination):
        """Seed a second name for the same file record."""
        self._check(_path(destination))
        self._files[_path(destination)] = self._file(_path(source))

    def realpath(self, path):
        return str(self._resolve(path, strict=False))

    def _resolve(self, path, *, strict):
        if "\0" in str(path):
            raise ValueError("embedded null byte")
        path = Path("/") / path
        for _ in range(40):
            for parent in (*reversed(path.parents), path):
                if parent in self.links:
                    path = _path(parent.parent / self.links[parent] / path.relative_to(parent))
                    break
            else:
                return _path(path)
        if strict:
            raise _error(errno.ELOOP, path)
        return _path(path)

    def expand_home(self, path, home):
        from dan.paths.home import expand_home
        return expand_home(os.fspath(path), home, self.homes.get)

    def link_target(self, path):
        if _path(path) not in self.links:
            raise OSError(errno.EINVAL, "not a link")
        return os.fspath(self.links[_path(path)])

    def link_mode(self, path):
        import stat
        if _path(path) in self.special_modes:
            return self.special_modes[_path(path)]
        if _path(path) in self.links:
            return stat.S_IFLNK | 0o777
        if not self.exists(path):
            raise FileNotFoundError(str(path))
        info = self.info(path)
        if info.is_dir:
            return stat.S_IFDIR | info.mode
        kinds = {"regular": stat.S_IFREG, "fifo": stat.S_IFIFO, "socket": stat.S_IFSOCK}
        return kinds[self._file(self.resolve(path)).kind] | info.mode

    def same_file(self, left, right):
        return self.info(left).inode == self.info(right).inode

    def glob(self, folder=None, pattern=None, *, root_dir=None):
        import fnmatch
        paths = folder is not None and pattern is not None
        root = _path(folder if paths else root_dir or ".")
        given = os.fspath(folder if pattern is None else pattern)
        mask = Path(given)
        matches = []
        for name in self._files.keys() | self._folders.keys() | self.links.keys():
            if not mask.is_absolute():
                if not name.is_relative_to(root) or name == root:
                    continue
                name = name.relative_to(root)
            if len(name.parts) == len(mask.parts) and all(
                fnmatch.fnmatchcase(s, pat) and (paths or not s.startswith(".") or pat.startswith("."))
                for s, pat in zip(name.parts, mask.parts)
            ):
                if paths:
                    matches.append(Path(os.path.normpath(folder)) / name)
                    continue
                found = iter(name.parts[1:] if mask.is_absolute() else name.parts)
                matches.append("/".join(p if p in ("", ".") else next(found) for p in given.split("/")))
        return sorted(matches) if paths else matches

    def walk(self, path):
        folder = _path(path)
        if folder not in self._folders:
            return
        dirs, files = [], []
        for name in self.list_folder(path):
            child = folder / name
            if child in self._folders or (child in self.links and self.is_dir(child)):
                dirs.append(name)
            else:
                files.append(name)
        yield str(path), dirs, files
        for name in dirs:
            if folder / name not in self.links:
                yield from self.walk(Path(path) / name)

    def write(self, path, data):
        with caller_named(path):
            record = self._file(self.resolve(path), 0o666)
            record.data = record_bytes(data)
            record.mtime_ns = self.clock.now_ns()

    def lock_descriptor(self, token):
        record, _ = self._held[token]
        return record.inode

    def read_bytes(self, path: FilePath, *, offset: int = 0, limit: int | None = None) -> bytes:
        check_range(path, offset, limit)
        with caller_named(path):
            data = self._file(self.resolve(path)).data
            return data[offset:] if limit is None else data[offset:offset + limit]

    def read_text(self, path: FilePath, *, errors: Decoding = "strict") -> str:
        return record_text(self.read_bytes(path), errors)

    def binary_lines(self, path):
        from io import BytesIO
        yield from BytesIO(self.read_bytes(path))

    def touch(self, path):
        with caller_named(path):
            name = self.resolve(path)
            record = self._folders.get(name) or self._file(name, 0o666)
            record.mtime_ns = record.atime_ns = self.clock.now_ns()

    def is_dir(self, path):
        try:
            return self.info(path).is_dir
        except OSError:
            return False

    def lines(self, path: FilePath, *, errors: Decoding = "strict") -> Iterator[str]:
        """Iterate UTF-8 records with universal newlines, preserving each line ending."""
        yield from StringIO(self.read_text(path, errors=errors))

    def read_manifest(self, path: FilePath, *, binary: bool = False) -> Team:
        return manifest_data(self.read_bytes(path), binary=binary)

    def write_text(self, path: FilePath, text: str, *, mode: int | None = None) -> None:
        with caller_named(path):
            self.write(path, text)
            if mode is not None:
                self._file(self.resolve(path)).mode = mode

    def write_atomic(self, path: FilePath, data: str | bytes, *, mode: int = 0o666,
                     durable: bool = False, preserve_mode: bool = False) -> None:
        with caller_named(path):
            name = _path(path)
            self._check(name)
            if preserve_mode:
                mode = self._files[name].mode if name in self._files else 0o644
            else:
                mode &= ~self.umask
            self._files[name] = self._new(mode, record_bytes(data))
            self._touch(name.parent)

    def create_exclusive(self, path: FilePath, data: str | bytes) -> bool:
        name = _path(path)
        with self._changed, caller_named(path):
            if name in self.links or name in self._files or name in self._folders:
                return False
            self._check(name)
            self._files[name] = self._new(0o666 & ~self.umask, record_bytes(data))
            self._touch(name.parent)
            return True

    def move_atomic(self, source: FilePath, target: FilePath) -> None:
        with caller_named(source):
            old, new = _path(source), _path(target)
            if old in self._folders:
                if new in self._files:
                    raise _error(errno.ENOTDIR, new)
                if new in self._folders and self.list_folder(new):
                    raise _error(errno.ENOTEMPTY, new)
                if not self.exists(new.parent):
                    raise _error(errno.ENOENT, new.parent)
                for entries in (self._files, self._folders, self.links, self._link_info):
                    for name in list(entries):
                        if name.is_relative_to(old):
                            entries[new / name.relative_to(old)] = entries.pop(name)
                self._touch(old.parent)
                self._touch(new.parent)
                return
            self._file(old)
            self._check(new)
            self._files[new] = self._files.pop(old)
            self._touch(old.parent)
            self._touch(new.parent)

    def append(self, path: FilePath, data: str | bytes, *, mode: int = 0o666, locked: bool = False) -> None:
        payload = record_bytes(data)
        with self._changed, caller_named(path):
            record = self._file(self.resolve(path), mode)
            record.data += payload
            if payload:
                record.mtime_ns = self.clock.now_ns()

    def ensure_folder(self, path, *, private=False):
        with caller_named(path):
            folder = _path(path)
            for parent in (*reversed(folder.parents), folder):
                if parent in self._files:
                    raise _error(errno.EEXIST if parent == folder else errno.ENOTDIR, parent)
                if parent not in self._folders:
                    self._folders[parent] = self._new(0o777 & ~self.umask)
            if private:
                self._folders[folder].mode = 0o700

    def temporary_folder(self, *, parent=None, prefix=None):
        with caller_named("temporary folder"):
            base = Path("/tmp") if parent is None else _path(parent)
            if parent is not None and base not in self._folders:
                raise _error(errno.ENOENT, base)
            stem = "dan-" if prefix is None else prefix
            while self.exists(folder := base / f"{stem}{next(self._ids)}"):
                pass
            self.ensure_folder(folder, private=True)
            self._scratch.add(folder)
            return str(folder)

    def discard_folder(self, path):
        folder = _path(path)
        if folder not in self._scratch:
            raise _error(errno.EINVAL, path)
        self.remove_tree(folder)
        self._scratch.remove(folder)

    def copy_metadata_and_bytes(self, source, target, *, follow_symlinks=True):
        with caller_named(source):
            if not follow_symlinks and _path(source) in self.links:
                self.symlink(target, self.link_target(source))
                return
            record = self._file(self.resolve(source))
            self.write_atomic(target, record.data)
            copied = self._file(_path(target))
            copied.mode, copied.mtime_ns = record.mode, record.mtime_ns

    def entries(self, path: FilePath) -> list[Path]:
        with caller_named(path):
            folder = self.resolve(path)
            if folder not in self._folders:
                self._file(folder)
                raise _error(errno.ENOTDIR, folder)
            return [Path(path) / p.name for entries in (self._files, self._folders, self.links)
                    for p in entries if p.parent == folder and p != folder]

    def list_folder(self, path: FilePath) -> list[str]:
        return sorted(p.name for p in self.entries(path))

    def info(self, path: FilePath, *, follow: bool = True) -> FileInfo:
        with caller_named(path):
            name = self.resolve(path) if follow else _path(path)
            if name in self.links and name not in self._link_info:
                self._link_info[name] = self._new(0o777, os.fsencode(self.links[name]))
            entry = self._folders.get(name) or self._link_info.get(name) or self._file(name)
            return FileInfo(len(entry.data), entry.mtime_ns, entry.inode, entry.mode, name in self._folders,
                            name in self._files and entry.kind == "regular",
                            atime_ns=entry.atime_ns, birth=entry.birth_ns / 1e9)

    def set_times_ns(self, path, atime, mtime):
        with caller_named(path):
            name = _path(path)
            self.info(name, follow=False)
            entry = self._folders.get(name) or self._link_info.get(name) or self._file(name)
            entry.atime_ns, entry.mtime_ns = atime, mtime

    def set_times(self, path, times):
        """Seed independent last-read and last-write times without accessing a host inode."""
        name = self.resolve(path)
        entry = self._folders.get(name) or self._file(name)
        entry.atime_ns, entry.mtime_ns = (round(t * 1e9) for t in times)

    def symlink(self, path, target):
        with caller_named(path):
            name = _path(path)
            self._check(name)
            if self.exists(name) or name in self.links:
                raise _error(errno.EEXIST, name)
            self.links[name] = os.fspath(target)
            self._touch(name.parent)

    def make_special(self, path: FilePath, kind: Literal["fifo", "socket"]) -> None:
        name = _path(path)
        if name in self.links or self.exists(name):
            raise _error(errno.EEXIST, name)
        self._file(name, 0o666).kind = kind

    def resolve(self, path: FilePath) -> Path:
        with caller_named(path):
            return self._resolve(path, strict=True)

    def is_link(self, path):
        return _path(path) in self.links

    def walk_files(self, folder):
        with caller_named(folder):
            root = _path(folder)
            links = (p for p in self.links if p.is_relative_to(root) and self.resolve(p) not in self._folders)
            files = (p for p in self._files if p.is_relative_to(root))
            return [Path(folder) / p.relative_to(root) for p in (*files, *links)]

    def clone_tree(self, source, target):
        source, target = self.resolve(source), _path(target)
        if not self.is_dir(source) or self.is_link(target) or self.exists(target):
            return False
        if target.is_relative_to(source) or not self.is_dir(target.parent) or target.parent in self.read_only:
            return False
        self.ensure_folder(target)
        try:
            for name in self.list_folder(source):
                child = source / name
                if self.is_link(child) or not self.is_dir(child):
                    self.copy_metadata_and_bytes(child, target / name, follow_symlinks=False)
                elif not self.clone_tree(child, target / name):
                    self.remove_tree(target)
                    return False
        except FileError:
            self.remove_tree(target)
            return False
        return True

    def remove_tree(self, folder):
        with caller_named(folder):
            folder = _path(folder)
            if folder not in self._folders:
                raise _error(errno.ENOENT, folder)
            for entries in (self._files, self._folders, self.links, self._link_info):
                for name in list(entries):
                    if name.is_relative_to(folder):
                        del entries[name]

    def chmod(self, path, mode):
        with caller_named(path):
            name = self.resolve(path)
            entry = self._folders.get(name) or self._file(name)
            entry.mode = mode

    def executable(self, path):
        return self.resolve(path) in self._files and bool(self.info(path).mode & 0o111)

    def exists(self, path: FilePath) -> bool:
        name = self.resolve(path)
        return name in self._files or name in self._folders

    def remove(self, path: FilePath, *, missing_ok: bool = False) -> None:
        with caller_named(path):
            name = _path(path)
            if name in self.links:
                del self.links[name]
                self._link_info.pop(name, None)
                self._touch(name.parent)
                return
            if missing_ok and not self.exists(name) and not any(p in self._files for p in name.parents):
                return
            self._file(name)
            del self._files[name]
            self._touch(name.parent)

    def lock(self, path: FilePath, *, timeout: float | None = None, create: bool = True,
             mode: int = 0o600, follow: bool = True, truncate: bool = False) -> int | None:
        if timeout is not None:
            timeout = duration(max(timeout, 0))
        with self._changed:
            if truncate and (not create or not follow):
                raise ValueError("truncate requires a writable, following lock")
            with caller_named(path):
                if not follow and self.is_link(path):
                    raise _error(errno.ELOOP, path)
                record = self._file(self.resolve(path), mode if create else None)
            if record.locked and timeout != 0:
                if record.holder != threading.get_ident():
                    self._changed.wait_for(lambda: not record.locked, timeout)
                self.clock.advance_until(timeout, lambda: not record.locked)
            if timeout is None:
                self._changed.wait_for(lambda: not record.locked)
            elif record.locked:
                return None
            record.locked = True
            record.holder = threading.get_ident()
            if truncate:
                record.data = b""
                record.mtime_ns = self.clock.now_ns()
            token = next(self._ids)
            self._held[token] = record, create
            return token

    def write_locked(self, token: int, data: str | bytes) -> None:
        with caller_named(f"lock {token}"), self._changed:
            if token not in self._held or not self._held[token][1]:
                raise _error(errno.EBADF, f"lock {token}")
            record, _ = self._held[token]
            record.data = record_bytes(data)
            record.mtime_ns = self.clock.now_ns()

    def unlock(self, token: int) -> None:
        with caller_named(f"lock {token}"), self._changed:
            if token not in self._held:
                raise _error(errno.EBADF, f"lock {token}")
            record, _ = self._held.pop(token)
            record.locked = False
            self._changed.notify_all()


class FakeBackupMarker:
    def __init__(self, *, available=True, refused=()):
        self.available = available
        self.refused = set(refused)
        self.excluded = set()

    def __call__(self, paths: list[str]) -> list[str]:
        if not self.available:
            return paths
        self.excluded.update(path for path in paths if path not in self.refused)
        return [path for path in paths if path in self.refused]
