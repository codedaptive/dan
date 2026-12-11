"""_free_gb: the free space of one volume, from shared's disk_free_gib, which counts purgeable space as macOS does."""
import sys
from pathlib import Path

# shared's helpers live in the repo's share/ folder, which is not a package; put it on the path (as herdr_ensure_server
# does) before importing from it.
if (share := str(Path(__file__).resolve().parents[4] / "share")) not in sys.path:
    sys.path.insert(0, share)
from codeteam_disk_free import disk_free_gib


def _free_gb(path: Path) -> float | None:
    """The free GiB of the volume holding path, to two places; None when disk_free_gib cannot read it."""
    free = disk_free_gib(path)
    return None if free is None else round(free, 2)
