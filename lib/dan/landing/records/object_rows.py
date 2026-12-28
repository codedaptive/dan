from __future__ import annotations

import json
from errno import ENOENT
from pathlib import Path

from dan.ports.landing import LandingPorts


def read_object_rows(ports: LandingPorts, path: Path) -> list[dict]:
    """The JSON object lines of path, in file order; none when it is missing."""
    try:
        lines = ports.files.read_text(path, errors="replace").splitlines()
    except OSError as exc:
        if exc.errno != ENOENT:
            raise
        return []
    rows = []
    for line in lines:
        try:
            row = json.loads(line)
        except ValueError:
            continue
        if isinstance(row, dict):
            rows.append(row)
    return rows
