"""R-27 config snapshots with explicit sandbox ownership or legacy full coverage."""

import os
from pathlib import Path
import stat
from collections.abc import Iterable


_State = tuple[int, int, int, bytes | str | None]


def _repo_path(entry: Path) -> Path | None:
    """Read jj's field-1, length-delimited repository path without following links."""
    metadata = entry / "metadata.binpb"
    try:
        if not stat.S_ISREG(metadata.lstat().st_mode):
            return None
        data = metadata.read_bytes()
    except OSError:
        # An unrelated jj process may replace or remove its own registry entry.
        return None
    if not data or data[0] != 10:
        return None
    size = shift = 0
    for offset, byte in enumerate(data[1:], 1):
        size |= (byte & 127) << shift
        if byte < 128:
            start = offset + 1
            return Path(os.fsdecode(data[start : start + size])) if len(data) >= start + size else None
        shift += 7
        if shift >= 64:
            return None
    return None


def _capture(root: Path, path: Path, entries: dict[str, _State]) -> None:
    info = path.lstat()
    if stat.S_ISLNK(info.st_mode):
        value = os.readlink(path)
    elif stat.S_ISREG(info.st_mode):
        value = path.read_bytes()
    else:
        value = None
    entries[str(path.relative_to(root))] = (info.st_mode, info.st_ino, info.st_mtime_ns, value)
    if stat.S_ISDIR(info.st_mode):
        for child in sorted(path.iterdir()):
            _capture(root, child, entries)


def jj_user_config_state(root: Path, sandbox_paths: Iterable[Path] | None = None) -> dict[str, _State]:
    """Snapshot owned entries, or the full tree for callers without an ownership scope.

    Explicit scopes exclude shared directory mtimes and unrelated registry entries.
    None preserves the legacy one-argument export's full, no-follow snapshot contract.
    """
    entries: dict[str, _State] = {}
    if sandbox_paths is None:
        if root.exists() or root.is_symlink():
            _capture(root, root, entries)
        return entries
    roots = tuple(Path(path).resolve() for path in sandbox_paths)
    config = root / "config.toml"
    if config.exists() or config.is_symlink():
        _capture(root, config, entries)
    repos = root / "repos"
    if not repos.is_dir() or repos.is_symlink():
        return entries
    for entry in sorted(repos.iterdir()):
        if entry.is_symlink() or not entry.is_dir():
            continue
        path = _repo_path(entry)
        if path is not None and any(path.is_relative_to(owned) for owned in roots):
            _capture(root, entry, entries)
    return entries
