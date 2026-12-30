import os
from collections.abc import Callable
from pathlib import Path

import pytest


def pinned_ccwko(home: Path, unset: Callable[[str], object] = pytest.fail) -> Path:
    name = os.environ.get("CCWKO_FEATURE_BINARY")
    if not name:
        unset("CCWKO_FEATURE_BINARY is not set")
    binary = Path(name)
    if not binary.is_absolute():
        pytest.fail("CCWKO_FEATURE_BINARY must be an absolute path")
    if not binary.is_file():
        pytest.fail("CCWKO_FEATURE_BINARY does not name an available file")
    local_bin = home / ".local/bin"
    local_bin.mkdir(parents=True, exist_ok=True)
    (local_bin / "ccwko").symlink_to(binary.resolve(strict=True))
    return binary.resolve(strict=True)
