# codechi:test zit
"""Contract for the hook's team session lookup."""
import pytest


@pytest.mark.parametrize("name,expected_key,expected_kind", [
    ("alpha", "alpha", "lane"),
    ("Coord-alpha", "alpha", "lane"),
    ("cOoRd-AlPhA", "alpha", "lane"),
    ("fixture-alpha", "alpha", "lane"),
    ("orc", "orc", "staff"),
    ("Helper", "Helper", "staff"),
    pytest.param("Other", "Other", "staff", id="external"),
    ("unknown", None, None),
])
def test_session(hook_team, name, expected_key, expected_kind):
    session = hook_team.session(name)
    if expected_key is None:
        assert session is None
    else:
        assert session is not None
        assert session.key == expected_key
        assert session.kind == expected_kind
