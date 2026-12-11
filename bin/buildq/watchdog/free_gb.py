from pathlib import Path

from codeteam_disk_free import disk_free_gib


def free_gb(path: Path | None = None) -> float | None:
    """Free space on the volume holding `path` (the home folder by default), in GB (1e9 bytes) so the GB limits in
    constants.py keep their meaning. The number is shared's disk_free_gib: the volume's available capacity for
    important usage. None when that call fails; there is no other source."""
    gib = disk_free_gib(path or Path.home())
    return None if gib is None else gib * 2 ** 30 / 1e9
