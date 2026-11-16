"""With CODETEAM_RIT_SELECTOR set, collect only the tests it picks (name_picks.py's rule)."""
import os
from pathlib import Path
import sys

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
from name_picks import picks  # noqa: E402


def pytest_collection_modifyitems(config: pytest.Config, items: list[pytest.Item]) -> None:
    selector = os.environ.get("CODETEAM_RIT_SELECTOR", "")
    if not selector:
        return
    # pytest needs the test_ prefix, so without dropping it the selector could never start a word in a function name.
    keep = [picks(selector, item.nodeid) or picks(selector, item.name.removeprefix("test_")) for item in items]
    dropped = [item for item, kept in zip(items, keep) if not kept]
    if dropped:
        config.hook.pytest_deselected(items=dropped)
    items[:] = [item for item, kept in zip(items, keep) if kept]
    config.get_terminal_writer().line(
        f"CODETEAM_RIT_SELECTOR={selector}: {len(items)} selected, {len(dropped)} deselected")
