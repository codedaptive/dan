from pathlib import Path

import pytest


def scratch_observer(root: Path, location: Path) -> Path:
    if location.name != "databases" or location.parent.name != "com.mootx01.ce":
        pytest.fail(f"Cannot derive scratch observer from catalog location: {location}")
    store = (location.parent / "moot-mgr" / "stats.sqlite").resolve()
    if not store.is_relative_to(root.resolve()):
        pytest.fail(f"Observer store outside {root}: {store}")
    return store
