"""A run's test group: CODETEAM_TEST_GROUP, else make's GROUP (Orc-Moot #3982), else unit."""
import pytest

import zone_tool.run_group as run_group


@pytest.mark.parametrize("test_group, group, expect", [
    (None, None, "unit"),
    (None, "integration", "integration"),
    (None, "  validation ", "validation"),
    ("integration", None, "integration"),
    ("validation", "unit", "validation"),
    ("  ", "integration", "integration"),
    ("  ", None, "unit"),
    (None, "  ", "unit"),
])
def test_group_reads_codeteam_test_group_then_group(monkeypatch, test_group, group, expect):
    for name, value in (("CODETEAM_TEST_GROUP", test_group), ("GROUP", group)):
        monkeypatch.delenv(name, raising=False)
        if value is not None:
            monkeypatch.setenv(name, value)
    assert run_group.test_group() == expect
