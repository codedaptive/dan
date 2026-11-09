"""A live run's results folder, written by the parent (run.py) only.

The sandboxed run has no write grant there (rr/sandbox.py layer 6 names only the run root and the run temp folder).
Its stdout and stderr reach the folder through file descriptors the parent opened itself and hands to the child, so
the child writes its own output stream and nothing else there. Every name the parent writes is created new:
O_CREAT|O_EXCL refuses an existing name (a planted symlink included, dangling or not) and O_NOFOLLOW refuses a
symlink as the last component; names are opened relative to a descriptor of the results folder, which was itself
made new (mkdir fails on any existing name) and opened with O_NOFOLLOW. Reading a file back also uses that
folder descriptor and O_NOFOLLOW, so a symlink at the file name is refused rather than followed.
"""
from __future__ import annotations

import os
import stat
from pathlib import Path

_DIR_FLAGS = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW | os.O_CLOEXEC
_NEW_FLAGS = os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW | os.O_CLOEXEC


class ResultsError(RuntimeError):
    """The results folder or a file in it could not be made new, or a file could not be read back safely."""


def make_dir(base: Path, name: str) -> int:
    """Make `<base>/<name>` new (mode 0700) and return a descriptor of it.

    `base` is made when absent and must be a real folder owned by this user (not a symlink); `name` is a single path
    component and must not exist in it. The caller closes the descriptor."""
    if not name or "/" in name or name in (".", ".."):
        raise ResultsError(f"not a single folder name: {name!r}")
    base = Path(base)
    try:
        base.mkdir(mode=0o700)
    except FileExistsError:
        pass
    st = os.lstat(base)
    if not stat.S_ISDIR(st.st_mode) or st.st_uid != os.getuid():
        raise ResultsError(f"{base} is not a folder of this user (a symlink, a file, or another owner)")
    bfd = os.open(base, _DIR_FLAGS)
    try:
        try:
            os.mkdir(name, 0o700, dir_fd=bfd)
        except FileExistsError as e:
            raise ResultsError(f"{base / name} exists; a results folder is made new for each run") from e
        return os.open(name, _DIR_FLAGS, dir_fd=bfd)
    finally:
        os.close(bfd)


def create(dir_fd: int, name: str) -> int:
    """Create `name` new in the folder `dir_fd` (mode 0600) and return a write descriptor; refused when the name
    exists in any form, a symlink included. The caller closes it."""
    if not name or "/" in name or name in (".", ".."):
        raise ResultsError(f"not a single file name: {name!r}")
    try:
        return os.open(name, _NEW_FLAGS, 0o600, dir_fd=dir_fd)
    except OSError as e:            # EEXIST for any existing name, ELOOP for a symlink
        raise ResultsError(f"refused to write {name}: {e}") from e


def read_file(dir_fd: int, name: str) -> bytes:
    """Read all of `name` relative to the results folder descriptor, without following a symlink."""
    if not name or "/" in name or name in (".", ".."):
        raise ResultsError(f"not a single file name: {name!r}")
    try:
        with os.fdopen(os.open(name, os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC, dir_fd=dir_fd), "rb") as stream:
            return stream.read()
    except OSError as e:
        raise ResultsError(f"refused to read {name}: {e}") from e


def write_new(dir_fd: int, name: str, data: bytes) -> None:
    """create() then write all of `data`."""
    fd = create(dir_fd, name)
    try:
        view = memoryview(data)
        while view:
            n = os.write(fd, view)
            view = view[n:]
    finally:
        os.close(fd)
