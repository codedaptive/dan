import subprocess
from pathlib import Path

import pytest

from .read_catalog import read_catalog


def scratch_catalog(root: Path, env: dict[str, str]) -> tuple[Path, dict[str, Path]]:
    try:
        result = subprocess.run(["mootx01", "db", "list"], cwd=root, env=env,
                                capture_output=True, text=True)
    except OSError as exc:
        pytest.fail(f"Cannot list scratch moot catalog: {exc}")
    return read_catalog(root, result.returncode, result.stdout, result.stderr)
