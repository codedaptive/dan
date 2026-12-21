# codechi:test zut
import pytest

from dan.manifest.landing import jin2


@pytest.mark.parametrize("manifest,expected", [
    pytest.param({}, False, id="no-land"),
    pytest.param({"land": {}}, False, id="no-jin-key"),
    pytest.param({"land": {"jin": 2}}, True, id="jin-integer-two"),
    pytest.param({"land": {"jin": 1}}, False, id="jin-integer-one"),
    pytest.param({"land": {"jin": "2"}}, False, id="jin-string-two"),
    pytest.param({"land": {"jin": True}}, False, id="jin-true"),
    pytest.param({"land": {"jin": 0, "root_files": ["jin.toml"]}}, False, id="jin-zero-overrides-root-files"),
])
def test_jin2(manifest, expected):
    assert jin2(manifest) is expected
