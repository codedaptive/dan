from pathlib import Path

import pytest

from .scratch_home_keys import SCRATCH_HOME_KEYS
from .stripped_key import stripped_key


def child_env_proof(root: Path, env: dict[str, str]) -> None:
    root = root.resolve()
    invalid = {key for key in env if stripped_key(key)}
    for key in SCRATCH_HOME_KEYS:
        try:
            if not env.get(key) or not Path(env[key]).resolve().is_relative_to(root):
                invalid.add(key)
        except (OSError, RuntimeError, ValueError):
            invalid.add(key)
    if invalid:
        pytest.fail(f"Unsafe scratch child environment for {root}: {', '.join(sorted(invalid))}")
