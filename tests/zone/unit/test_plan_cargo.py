# codechi:test zut
import pytest

from dan.zone.plan import plan_tests


@pytest.mark.parametrize("rel,owned,group,use_root,nested,expected", [
    pytest.param("crates/sink/tests/flush.rs", False, "unit", True, False, [("cargo", "crates/sink/tests/flush.rs")], id="direct"),
    pytest.param("crates/sink/tests/flush.rs", True, "unit", True, False, [("cargo", "crates/sink/tests/flush.rs")], id="owned"),
    pytest.param("crates/sink/tests/flush.rs", True, "unit", False, False, [], id="default"),
    pytest.param("crates/sink/tests/flush.rs", False, "integration", True, False, [], id="integration"),
    pytest.param("crates/sink/src/lib.rs", False, "unit", True, False, [], id="source"),
    pytest.param("crates/sink", True, "unit", True, False, [("cargo", "crates/sink/tests/flush.rs")], id="folder-owned"),
    pytest.param("crates/sink", True, "unit", False, False, [], id="folder-landing"),
    pytest.param("crates/sink/tests/flush.rs", False, "unit", True, True, [("cargo", "crates/sink/tests/flush.rs")], id="flattened"),
])
def test_plan_cargo(zone_ports, crate_tree, rel, owned, group, use_root, nested, expected):
    if nested:
        zone_ports.files.ensure_folder(crate_tree / "crates/sink/vendor/copy")
        zone_ports.files.write_text(crate_tree / "crates/sink/vendor/copy/Cargo.toml", '[package]\nname = "obs-sink"\n')
    kwargs = {"rust_root": crate_tree} if use_root else {}
    assert plan_tests(crate_tree / rel, rel, owned, group, ports=zone_ports, **kwargs) == (expected, [])
