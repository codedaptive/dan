import subprocess
from pathlib import Path

import pytest

from .planned_estate import planned_estate
from .scratch_catalog import scratch_catalog


def scratch_estate(root: Path, env: dict[str, str], name: str = "dan-contract") -> tuple[Path, Path]:
    location, estates = scratch_catalog(root, env)
    estate = planned_estate(root, location, estates, name)
    try:
        result = subprocess.run(["mootx01", "db", "create", name, "--no-encrypt"],
                                cwd=root, env=env, capture_output=True, text=True)
    except OSError as exc:
        pytest.fail(f"Cannot register scratch estate {name}: {exc}")
    if result.returncode:
        pytest.fail(f"Scratch estate registration failed: {result.stdout}{result.stderr}")
    current, registered = scratch_catalog(root, env)
    if current != location:
        pytest.fail(f"Scratch catalog location changed from {location} to {current}")
    if registered.get(name) != estate:
        pytest.fail(f"Expected {name} at {estate}, got {registered.get(name)}")
    return estate, location
