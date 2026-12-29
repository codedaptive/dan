# codechi:test zut
import pytest

from dan.hooks.tool_kind import tool_kind


@pytest.mark.parametrize("name,expected", [
    ("Bash", "shell"),
    ("Edit", "write"),
    ("Write", "write"),
    ("MultiEdit", "write"),
    ("NotebookEdit", "write"),
    ("apply_patch", "patch"),
    ("Agent", "agent"),
    ("Task", "agent"),
    ("spawn_agent", "agent"),
    ("collaborationspawn_agent", "agent"),
    ("unknown", None),
])
def test_tool_kind(name, expected):
    assert tool_kind(name) == expected
