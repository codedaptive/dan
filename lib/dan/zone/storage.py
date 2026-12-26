"""Queries on a zone's file store. Walking honours callers pruning the yielded directory list."""
from contextlib import contextmanager
from fnmatch import fnmatchcase
from pathlib import Path

from dan.model.errors import FileError, TextError
from dan.paths.skipped_folder import skipped_folder


def write_in_place(path, text, *, ports):
    """Preserve Path.write_text's inode, symlink and exception semantics for zone records."""
    try:
        ports.files.write_text(path, text)
    except (FileError, TextError) as error:
        if error.__cause__ is not None:
            raise error.__cause__ from None
        if isinstance(error, FileError):
            raise OSError(error.errno, error.strerror, str(path)) from None
        raise


@contextmanager
def locked(path, *, mode=0o600, follow=True, ports):
    token = ports.files.lock(path, mode=mode, follow=follow)
    try:
        yield
    finally:
        ports.files.unlock(token)


def is_dir(path, *, ports):
    try:
        return ports.files.info(path).is_dir
    except OSError:
        return False


def is_file(path, *, ports):
    try:
        return ports.files.info(path).is_file
    except OSError:
        return False


def children(path, *, ports):
    return (Path(path) / name for name in ports.files.list_folder(path))


def walk(path, *, ports):
    try:
        names = ports.files.list_folder(path)
    except OSError:
        return
    dirs, files = [], []
    for name in names:
        (dirs if is_dir(Path(path) / name, ports=ports) else files).append(name)
    yield str(path), dirs, files
    for name in dirs:
        child = Path(path) / name
        if not ports.files.is_link(child):
            yield from walk(child, ports=ports)


def pruned_walk(path, *, skip_dirs, ports):
    """Each folder under path, relative to it, with its files; dot folders and skip_dirs are never entered."""
    for here, dirs, files in walk(path, ports=ports):
        dirs[:] = sorted(d for d in dirs if not skipped_folder(d, skip_dirs))
        yield str(Path(here).relative_to(path)), files


def matches(path, pattern, *, ports):
    head, _, tail = pattern.partition("/")
    if head == "**":
        for base, _, files in walk(path, ports=ports):
            yield from (Path(base) / f for f in files if fnmatchcase(f, tail))
    elif is_dir(path, ports=ports):
        for child in children(path, ports=ports):
            if fnmatchcase(child.name, head):
                if tail:
                    yield from matches(child, tail, ports=ports)
                else:
                    yield child
