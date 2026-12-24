# codechi:test zut
import pytest

from dan.zone.plan import plan_tests


@pytest.mark.parametrize("rel,owned,group,use_root,expected", [
    ("crates/sink/tests/flush.rs", False, "unit", True, [("cargo", "crates/sink/tests/flush.rs")]),
    ("crates/sink/tests/flush.rs", True, "unit", True, [("cargo", "crates/sink/tests/flush.rs")]),
    ("crates/sink/tests/flush.rs", True, "unit", False, []),
    ("crates/sink/tests/flush.rs", False, "integration", True, []),
    ("crates/sink/src/lib.rs", False, "unit", True, []),
    ("crates/sink", True, "unit", True, [("cargo", "crates/sink/tests/flush.rs")]),
    ("crates/sink", True, "unit", False, []),
], ids=["direct", "owned", "default", "integration", "source", "folder-owned", "folder-landing"])
def test_plan_cargo(zone_ports, crate_tree, rel, owned, group, use_root, expected):
    kwargs = {"rust_root": crate_tree} if use_root else {}
    assert plan_tests(crate_tree / rel, rel, owned, group, ports=zone_ports, **kwargs) == (expected, [])
