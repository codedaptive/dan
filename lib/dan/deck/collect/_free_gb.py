"""_free_gb: the free space of one volume, from the disk_free_gib port, which counts purgeable space as macOS does."""

from pathlib import Path


def _free_gb(ports, path: Path) -> float | None:
    """The free GiB of the volume holding path, to two places; None when disk_free_gib cannot read it."""
    free = ports.disk_free_gib(path)
    return None if free is None else round(free, 2)
