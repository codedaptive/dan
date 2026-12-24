import subprocess
from pathlib import Path

import pytest

from .child_effects_proof import child_effects_proof
from .child_output_proof import child_output_proof
from .planned_estate import planned_estate
from .scratch_catalog import scratch_catalog
from .scratch_home import scratch_home


def scratch_estate(root: Path, env: dict[str, str], name: str = "dan-contract") -> tuple[Path, Path]:
    before = frozenset(root.rglob("*"))
    location, estates = scratch_catalog(root, env)
    estate = planned_estate(root, location, estates, name)
    try:
        result = subprocess.run(["mootx01", "db", "create", name, "--no-encrypt"],
                                cwd=scratch_home(root), env=env, capture_output=True, text=True)
    except OSError as exc:
        pytest.fail(f"Cannot register scratch estate {name}: {exc}")
    if result.returncode:
        pytest.fail(f"Scratch estate registration failed: {result.stdout}{result.stderr}")
    child_output_proof(root, result.stdout + result.stderr)
    after = frozenset(root.rglob("*"))
    child_effects_proof(root, estate, before, after)
    current, registered = scratch_catalog(root, env)
    if current != location:
        pytest.fail(f"Scratch catalog location changed from {location} to {current}")
    if registered.get(name) != estate:
        pytest.fail(f"Expected {name} at {estate}, got {registered.get(name)}")
    return estate, location
