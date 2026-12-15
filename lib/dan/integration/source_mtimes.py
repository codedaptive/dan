"""Give a cloned tree's unchanged files the mtimes of their source tree.

A fresh checkout gives every source file a new mtime, while build output cloned
from another tree is older, so cargo marks every crate Dirty and rebuilds. After
the clone, each file in the destination whose bytes match the same file in the
source takes the source's mtime, and the build output reads as fresh again.

Folders named in _SKIPPED_DIRS are pruned at any depth, so their files keep
their own mtimes: VCS metadata, cargo, SwiftPM and Xcode build output, and
installed node_modules; a source folder given one of these names is skipped
too. Walking the large ones would slow worktree creation.
"""

from pathlib import Path

from dan.ports.files import Files

_SKIPPED_DIRS = frozenset(
    {".git", "cargo-target", "target", "DerivedData", ".build", "node_modules"}
)
_CHUNK = 1 << 20


def _same_bytes(files: Files, a: Path, b: Path) -> bool:
    offset = 0
    while True:
        chunk = files.read_bytes(a, offset=offset, limit=_CHUNK)
        if chunk != files.read_bytes(b, offset=offset, limit=_CHUNK):
            return False
        if not chunk:
            return True
        offset += len(chunk)


def _copy_mtime(files: Files, source_file: Path, dest_file: Path) -> None:
    dest = files.info(dest_file, follow=False)
    if not dest.is_file:
        return
    source = files.info(source_file, follow=False)
    if not source.is_file or source.size != dest.size:
        return
    if source.mtime_ns == dest.mtime_ns or not _same_bytes(files, source_file, dest_file):
        return
    files.set_times_ns(dest_file, dest.atime_ns, source.mtime_ns)


def source_mtimes(source_tree: str | Path, dest_tree: str | Path, *, files: Files) -> None:
    """Set each dest file identical to its source counterpart to the source's mtime."""
    source_root, dest_root = Path(source_tree), Path(dest_tree)
    if not files.is_dir(source_root):
        return
    for dirpath, dirnames, filenames in files.walk(dest_root):
        dirnames[:] = [d for d in dirnames if d not in _SKIPPED_DIRS]
        rel = Path(dirpath).relative_to(dest_root)
        for name in filenames:
            try:
                _copy_mtime(files, source_root / rel / name, Path(dirpath) / name)
            except OSError:
                continue
