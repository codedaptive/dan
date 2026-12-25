# codechi:test zut
import pytest

from dan.manifest.staff import staff


@pytest.mark.parametrize("manifest,expected", [
    pytest.param({}, ["orc"], id="no-assistants"),
    pytest.param({"assistants": [{"name": "Helper"}]}, ["orc", "Helper"], id="one-managed"),
    pytest.param({"assistants": [{"name": "Bob", "external": True}]}, ["orc"], id="one-external"),
    pytest.param({"assistants": [{"name": "Helper", "external": False}]}, ["orc", "Helper"], id="external-false"),
    pytest.param({"assistants": [{"name": "A"}, {"name": "B"}, {"name": "A"}]}, ["orc", "A", "B"], id="repeated-name"),
    pytest.param({"assistants": [{"name": "A"}, {"name": "A", "external": True}]}, ["orc"], id="repeated-last-external"),
    pytest.param({"assistants": [{"name": "orc"}, {"name": "Helper"}]}, ["orc", "Helper"], id="assistant-named-orc"),
    pytest.param({"assistants": [{"name": "Zed"}, {"name": "Amy", "external": True}, {"name": "Mid"}]},
                 ["orc", "Zed", "Mid"], id="order-kept"),
])
def test_staff(manifest, expected):
    assert staff(manifest) == expected
