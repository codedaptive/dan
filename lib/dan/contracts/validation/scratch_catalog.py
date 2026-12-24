import subprocess
from pathlib import Path

import pytest

from .child_env_proof import child_env_proof
from .child_output_proof import child_output_proof
from .read_catalog import read_catalog
from .scratch_home import scratch_home


def scratch_catalog(root: Path, env: dict[str, str]) -> tuple[Path, dict[str, Path]]:
    child_env_proof(root, env)
    try:
        result = subprocess.run(["mootx01", "db", "list"], cwd=scratch_home(root), env=env,
                                capture_output=True, text=True)
    except OSError as exc:
        pytest.fail(f"Cannot list scratch moot catalog: {exc}")
    child_output_proof(root, result.stdout + result.stderr)
    return read_catalog(root, result.returncode, result.stdout, result.stderr)
