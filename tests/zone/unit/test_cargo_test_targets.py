# codechi:test zut
import pytest

from dan.testing.zone import fake_tree
from dan.zone.plan_legs import plan_legs


@pytest.mark.parametrize("manifest,sources,expected", [
    pytest.param(
        '[package]\nname = "atlas"\n[[test]]\nname = "renamed_api"\npath = "tests/api/main.rs"\n',
        ("tests/api/main.rs",), ("renamed_api",), id="renamed-by-path"),
    pytest.param(
        '[package]\nname = "atlas"\n[[test]]\nname = "custom"\npath = "tests/custom/spec.rs"\n',
        ("tests/custom/spec.rs",), ("custom",), id="custom-path"),
    pytest.param(
        '[package]\nname = "atlas"\nautotests = false\n',
        ("tests/api/main.rs",), (), id="autotests-disabled"),
    pytest.param(
        '[package]\nname = "atlas"\nautotests = false\n[[test]]\nname = "chosen"\n',
        ("tests/chosen.rs", "tests/other.rs"), ("chosen",), id="default-file-only"),
    pytest.param(
        '[package]\nname = "atlas"\nautotests = false\n[[test]]\nname = "chosen"\n',
        ("tests/chosen/main.rs", "tests/other.rs"), ("chosen",), id="default-directory-only"),
    pytest.param(
        '[package]\nname = "atlas"\n[[test]]\nname = "custom"\npath = "tests/custom/spec.rs"\n',
        ("tests/api/main.rs", "tests/db.rs", "tests/custom/spec.rs"),
        ("api", "custom", "db"), id="auto-with-declared"),
    pytest.param(
        '[package]\nname = "atlas"\n[[test]]\nname = "external"\npath = "src/external.rs"\n',
        ("tests/api/main.rs", "src/external.rs"), ("api",), id="outside-folder"),
    pytest.param(
        '[package]\nname = "atlas"\n[[test]]\nname = "api"\npath = "src/external.rs"\n',
        ("tests/api/main.rs", "src/external.rs"), (), id="outside-replaces-auto-name"),
    pytest.param(
        '[package]\nname = "atlas"\nautotests = false\n[[test]]\npath = "tests/api/main.rs"\n',
        ("tests/api/main.rs",), (), id="nameless-declaration"),
    pytest.param(
        'test = "wrong"\n[package]\nname = "atlas"\nautotests = false\n',
        ("tests/api/main.rs",), (), id="wrong-test-type"),
    pytest.param(
        '[package]\nname = "atlas"\nautotests = false\n[[test]]\nname = "missing"\npath = "tests/missing.rs"\n',
        ("tests/api/main.rs",), (), id="missing-declared-source"),
    pytest.param('[package\nname = "atlas"\n', ("tests/api/main.rs",), (), id="malformed-manifest"),
    pytest.param('package = "atlas"\n', ("tests/api/main.rs",), (), id="wrong-package-type"),
    pytest.param(None, ("tests/api/main.rs",), (), id="missing-manifest"),
])
def test_plan_legs_declared_cargo_targets(zone_ports, tmp_path, manifest, sources, expected):
    files = {f"crates/atlas/{source}": "" for source in sources}
    if manifest is not None:
        files["crates/atlas/Cargo.toml"] = manifest
    fake_tree(zone_ports.files, tmp_path, files)
    legs = [("cargo", "crates/atlas", expected)] if expected else []
    assert plan_legs(tmp_path / "crates/atlas/tests", "crates/atlas/tests", True,
                     "unit", False, ports=zone_ports) == (legs, [], [])
