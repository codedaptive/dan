# codechi:test zut
import pytest

from dan.testing.zone import fake_tree
from dan.zone.is_cargo_package import is_cargo_package


@pytest.mark.parametrize("manifest,expected", [
    pytest.param('[package]\nname = "example"\nversion = "1.0.0"\n', True, id="package"),
    pytest.param('[workspace]\nmembers = ["crates/*"]\n', False, id="workspace"),
    pytest.param('[package\nname = "broken"\n', False, id="malformed"),
    pytest.param(None, False, id="missing"),
])
def test_is_cargo_package(zone_ports, tmp_path, manifest, expected):
    if manifest is not None:
        fake_tree(zone_ports.files, tmp_path, {"crate/Cargo.toml": manifest})
    assert is_cargo_package(tmp_path / "crate", ports=zone_ports) is expected
