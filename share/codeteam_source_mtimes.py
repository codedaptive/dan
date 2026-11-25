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

import os
import stat
from pathlib import Path

_SKIPPED_DIRS = frozenset(
    {".git", ".jj", "cargo-target", "target", "DerivedData", ".build", "node_modules"}
)
_CHUNK = 1 << 20


def _same_bytes(a: Path, b: Path) -> bool:
    with a.open("rb") as fa, b.open("rb") as fb:
        while True:
            ca = fa.read(_CHUNK)
            if ca != fb.read(_CHUNK):
                return False
            if not ca:
                return True


def _copy_mtime(source_file: Path, dest_file: Path) -> None:
    dest = os.lstat(dest_file)
    if not stat.S_ISREG(dest.st_mode):
        return
    source = os.lstat(source_file)
    if not stat.S_ISREG(source.st_mode) or source.st_size != dest.st_size:
        return
    if source.st_mtime_ns == dest.st_mtime_ns or not _same_bytes(source_file, dest_file):
        return
    os.utime(dest_file, ns=(dest.st_atime_ns, source.st_mtime_ns), follow_symlinks=False)


def source_mtimes(source_tree: str | Path, dest_tree: str | Path) -> None:
    """Set each dest file identical to its source counterpart to the source's mtime."""
    source_root, dest_root = Path(source_tree), Path(dest_tree)
    if not source_root.is_dir():
        return
    for dirpath, dirnames, filenames in os.walk(dest_root, followlinks=False):
        dirnames[:] = [d for d in dirnames if d not in _SKIPPED_DIRS]
        rel = Path(dirpath).relative_to(dest_root)
        for name in filenames:
            try:
                _copy_mtime(source_root / rel / name, Path(dirpath) / name)
            except OSError:
                continue
