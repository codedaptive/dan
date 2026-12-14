from pathlib import Path

from dan.model.errors import ProcessError


def free_gb(ports, path: Path | None = None) -> float | None:
    """Free space on the volume holding `path` (the home folder by default), in GB (1e9 bytes) so the GB limits in
    constants.py keep their meaning. The number is the disk_free_gib port: the volume's available capacity for
    important usage. None when that call fails; there is no other source."""
    try:
        gib = ports.rules.free_gib(path or ports.home, proc=ports.proc)
    except ProcessError:
        return None
    return None if gib is None else gib * 2 ** 30 / 1e9
