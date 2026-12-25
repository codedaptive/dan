# codechi:test zut
import pytest

from dan.manifest.assistants_by_name import assistants_by_name


@pytest.mark.parametrize("manifest,expected,order", [
    pytest.param({}, {}, [], id="no-assistants"),
    pytest.param({"assistants": [{"name": "A", "tier": "x"}, {"name": "A", "tier": "y"}]},
                 {"A": {"name": "A", "tier": "y"}}, ["A"], id="repeated-last-value"),
    pytest.param({"assistants": [{"name": "A", "tier": "x"}, {"name": "B"}, {"name": "A", "tier": "y"}]},
                 {"A": {"name": "A", "tier": "y"}, "B": {"name": "B"}}, ["A", "B"], id="repeated-first-position"),
])
def test_assistants_by_name(manifest, expected, order):
    result = assistants_by_name(manifest)
    assert result == expected
    assert list(result) == order
