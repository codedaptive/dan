"""Which disposable files an index holds, and the identity of each."""
from pathlib import Path

from dan.zone.storage import children, is_dir

DISPOSABLE = ("ccting.db", "ccting.db-shm", "ccting.db-wal", "writer.pid")


def check_index_files(index, ports) -> dict[Path, tuple[int, int, int]]:
    """The listed regular files directly in the index, each with its inode, size and modification time."""
    if not is_dir(index, ports=ports):
        return {}
    found = {}
    for path in children(index, ports=ports):
        if path.name in DISPOSABLE:
            try:
                info = ports.files.info(path, follow=False)
            except OSError:
                continue
            if info.is_file:
                found[path] = (info.inode, info.size, info.mtime_ns)
    return found
