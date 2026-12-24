from __future__ import annotations

from pathlib import Path

from dan.buildq.dependencies import SlotPorts

STREAMS = {1: ".out", 2: ".err"}


def relay_streams(ports: SlotPorts, job: Path, offsets: dict[int, int]) -> dict[int, int]:
    """Writes what the job's stream copies gained since offsets to this process's own streams, raw, and returns the
    new offsets."""
    moved = {}
    for fd, suffix in STREAMS.items():
        try:
            data = ports.files.read_bytes(job.with_suffix(suffix), offset=offsets[fd])
        except OSError:
            data = b""
        if data:
            ports.write_stream(fd, data)
        moved[fd] = offsets[fd] + len(data)
    return moved
