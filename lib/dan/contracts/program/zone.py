"""Use the same rule implementation with a real or in-memory file store."""
from pathlib import Path

import pytest

from dan.contracts.program.files import files, record_folder  # noqa: F401 (shared pytest fixtures)


@pytest.fixture
def rules(files, monkeypatch):
    root = Path(__file__).resolve().parents[4]
    for folder in ("bin", "share"):
        monkeypatch.syspath_prepend(str(root / folder))
    from dan.program.zone_rules import ZoneRules

    return ZoneRules(files)
