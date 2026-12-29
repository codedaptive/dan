# codechi:test zut
import pytest

from dan.zone.is_cargo_package_table import is_cargo_package_table


@pytest.mark.parametrize("manifest,expected", [
    pytest.param({"package": {"name": "example"}}, True, id="package"),
    pytest.param({"workspace": {"members": ["crates/*"]}}, False, id="workspace"),
    pytest.param({"package": "example"}, False, id="non-table-package"),
    pytest.param({}, False, id="empty"),
    pytest.param(None, False, id="missing"),
])
def test_is_cargo_package_table(manifest, expected):
    assert is_cargo_package_table(manifest) is expected
