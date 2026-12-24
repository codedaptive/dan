import contextlib
import json
from pathlib import Path


def write_record(ports, path: str, fields: dict, code: int) -> None:
    """Writes the --record FILE object: fields plus the exit this call returns (128+N for a tool killed by signal
    N). A record that cannot be written is skipped."""
    with contextlib.suppress(OSError):
        ports.files.write_atomic(Path(path), json.dumps({**fields, "exit": 128 - code if code < 0 else code}))
