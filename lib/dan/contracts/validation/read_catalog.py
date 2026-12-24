import re
from pathlib import Path

import pytest


def read_catalog(root: Path, returncode: int, stdout: str, stderr: str) -> tuple[Path, dict[str, Path]]:
    output = stdout + stderr
    header = re.search(r"(?m)^Estates \(default location (/.+)\):\s*$", stdout)
    if returncode or not header:
        pytest.fail(f"moot catalog is not proven scratch: {output}")
    root = root.resolve()
    location = Path(header.group(1)).resolve()
    if not location.is_relative_to(root):
        pytest.fail(f"moot default location outside {root}: {output}")
    estates = {}
    for line in stdout[header.end():].splitlines():
        if not line.strip():
            continue
        entry = re.fullmatch(r"\s*(\S+)\s+(?:\(active\)\s+)?(/.*)\s*", line)
        if not entry:
            pytest.fail(f"Unrecognized moot catalog entry: {output}")
        path = Path(entry.group(2).strip()).resolve()
        if not path.is_relative_to(root):
            pytest.fail(f"moot estate outside {root}: {output}")
        estates[entry.group(1)] = path
    return location, estates
