"""stamp_levels: a document's level is the highest owed across published rows; None when only hand rows named it."""
import importlib

import pytest

cl = importlib.import_module("land-v55-setup").load_entry("cl_stamp_levels")


@pytest.mark.parametrize("first,second,expected", [
    ("hand", "minor", "minor"),
    ("minor", "hand", "minor"),
    ("hand", "hand", None),
    ("patch", "major", "major"),
])
def test_stamp_levels(first, second, expected):
    take = [{"docs": {"a/A_SPEC.md": first}, "together": []},
            {"docs": {"a/A_SPEC.md": second}, "together": []}]
    assert cl.stamp_levels(take)[0]["a/A_SPEC.md"] == expected
