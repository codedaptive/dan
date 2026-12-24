# codechi:test zut
import pytest

from dan.manifest.v54_refusal import v54_refusal

LINE = "v5.4 landing no longer exists; remove v55 = false"


@pytest.mark.parametrize("manifest,expected", [
    pytest.param({"land": {"enabled": True, "v55": False}}, LINE, id="enabled-v55-false"),
    pytest.param({"land": {"enabled": True, "v55": True}}, None, id="enabled-v55-true"),
    pytest.param({"land": {"enabled": True}}, None, id="enabled-v55-missing"),
    pytest.param({"land": {"enabled": True, "v55": 1}}, LINE, id="enabled-v55-integer-one"),
    pytest.param({"land": {"enabled": True, "v55": "true"}}, LINE, id="enabled-v55-string-true"),
    pytest.param({"land": {"enabled": True, "v55": 0}}, LINE, id="enabled-v55-integer-zero"),
    pytest.param({"land": {"enabled": False, "v55": False}}, None, id="enabled-false-v55-false"),
    pytest.param({"land": {"v55": False}}, None, id="enabled-missing-v55-false"),
    pytest.param({"land": {"enabled": "true", "v55": False}}, None, id="enabled-string-v55-false"),
    pytest.param({"land": 1}, None, id="land-not-a-table"),
    pytest.param({}, None, id="no-land"),
])
def test_v54_refusal(manifest, expected):
    assert v54_refusal(manifest) == expected
