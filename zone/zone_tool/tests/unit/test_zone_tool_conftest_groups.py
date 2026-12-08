"""Collection skips items outside their selected test group."""
from types import SimpleNamespace

import pytest

from zone_tool.tests import conftest


@pytest.mark.parametrize(
    "codeteam_group,group,folder,skipped",
    [
        (None, None, "validation", True),
        ("validation", None, "validation", False),
        (None, None, "integration", True),
        ("integration", None, "integration", False),
        ("validation", None, "integration", True),
        (None, "integration", "integration", False),
        (None, "validation", "validation", False),
        (None, None, "unit", False),
        ("integration", None, "unit", False),
        ("validation", "integration", "integration", True),
        (None, None, "unit/validation", True),
        (None, None, "validation/sub", True),
        ("validation", None, "validation/sub", False),
        (None, None, "integration/unit", False),
    ],
)
def test_pytest_collection_modifyitems(codeteam_group, group, folder, skipped, monkeypatch):
    for name, value in (("CODETEAM_TEST_GROUP", codeteam_group), ("GROUP", group)):
        if value is None:
            monkeypatch.delenv(name, raising=False)
        else:
            monkeypatch.setenv(name, value)
    markers = []
    item = SimpleNamespace(path=conftest.HERE / folder / "test_example.py", add_marker=markers.append)
    conftest.pytest_collection_modifyitems([item])
    assert any(marker.name == "skip" for marker in markers) is skipped
