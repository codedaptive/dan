"""Use the same rule implementation with a real or in-memory file store."""

import pytest


@pytest.fixture
def rules(files):
    from dan.program.zone_rules import ZoneRules

    return ZoneRules(files)
