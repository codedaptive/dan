# codechi:test zut
import pytest

from dan.zone.plan import plan_tests


@pytest.mark.parametrize("rel,owned,group,use_root,nested,expected,extra_files", [
    pytest.param("crates/sink/tests/flush.rs", False, "unit", True, False, [("cargo", "crates/sink/tests/flush.rs")], {}, id="direct"),
    pytest.param("crates/sink/tests/flush.rs", True, "unit", True, False, [("cargo", "crates/sink/tests/flush.rs")], {}, id="owned"),
    pytest.param("crates/sink/tests/flush.rs", True, "unit", False, False, [], {}, id="default"),
    pytest.param("crates/sink/tests/flush.rs", False, "integration", True, False, [], {}, id="integration"),
    pytest.param("crates/sink/src/lib.rs", False, "unit", True, False, [], {}, id="source"),
    pytest.param("crates/sink", True, "unit", True, False, [("cargo", "crates/sink/tests/flush.rs")], {}, id="folder-owned"),
    pytest.param("crates/sink", True, "unit", False, False, [], {}, id="folder-landing"),
    pytest.param("crates/sink/tests/flush.rs", False, "unit", True, True, [("cargo", "crates/sink/tests/flush.rs")], {}, id="flattened"),
    pytest.param("crates/sink/tests/validation/concurrency.rs", True, "unit", True, False,
                 [("cargo", "crates/sink/tests/validation/concurrency.rs")],
                 {"tests/validation/main.rs": "mod concurrency;\n", "tests/validation/concurrency.rs": ""}, id="module"),
    pytest.param("crates/sink/tests/helpers/x.rs", True, "unit", True, False, [],
                 {"tests/helpers/x.rs": ""}, id="unreachable-module"),
    pytest.param("crates/sink/tests/validation/my-mod.rs", True, "unit", True, False, [],
                 {"tests/validation/main.rs": "", "tests/validation/my-mod.rs": ""}, id="unnameable-module"),
    pytest.param("crates/sink", True, "unit", True, False, [("cargo", "crates/sink/tests/flush.rs")],
                 {"tests/validation/main.rs": "mod concurrency;\n", "tests/validation/concurrency.rs": ""}, id="folder-excludes-modules"),
    pytest.param("crates/sink/tests/validation/helpers/x.rs", True, "unit", True, False, [],
                 {"tests/validation/main.rs": "mod other;\n", "tests/validation/helpers/x.rs": ""}, id="undeclared-first-segment"),
    pytest.param("crates/sink/tests/validation/a/b.rs", True, "unit", True, False, [],
                 {"tests/validation/main.rs": "mod a;\n", "tests/validation/a/mod.rs": "",
                  "tests/validation/a/b.rs": ""}, id="undeclared-deeper"),
    pytest.param("crates/sink/tests/validation/concurrency.rs", True, "unit", True, False,
                 [("cargo", "crates/sink/tests/validation/concurrency.rs")],
                 {"tests/validation/main.rs": "pub mod concurrency {\n}\n", "tests/validation/concurrency.rs": ""}, id="pub-inline-module"),
])
def test_plan_cargo(zone_ports, crate_tree, rel, owned, group, use_root, nested, expected, extra_files):
    for extra, content in extra_files.items():
        path = crate_tree / "crates/sink" / extra
        zone_ports.files.ensure_folder(path.parent)
        zone_ports.files.write_text(path, content)
    if nested:
        zone_ports.files.ensure_folder(crate_tree / "crates/sink/vendor/copy")
        zone_ports.files.write_text(crate_tree / "crates/sink/vendor/copy/Cargo.toml", '[package]\nname = "obs-sink"\n')
    kwargs = {"rust_root": crate_tree} if use_root else {}
    assert plan_tests(crate_tree / rel, rel, owned, group, ports=zone_ports, **kwargs) == (expected, [])
