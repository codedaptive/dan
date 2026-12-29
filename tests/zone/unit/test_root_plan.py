# codechi:test zut
import pytest

from dan.testing.zone import fake_tree
from dan.zone.root_plan import root_plan


@pytest.mark.parametrize("rel,group,kinds,files,expected", [
    pytest.param(
        "crate", "unit", False, ("Cargo.toml", "test_a.py", "tests/check.sh"),
        ([], [], True, ["test_a.py"]), id="cargo-in-group",
    ),
    pytest.param(
        "tests/integration/crate", "unit", False, ("Cargo.toml", "test_a.py"),
        ([], [], False, ["test_a.py"]), id="cargo-out-of-group",
    ),
    pytest.param(
        "tests/integration/package", "integration", True, ("Package.swift", "tests/check.sh"),
        ([], [], True, []), id="swift-in-group",
    ),
    pytest.param(
        "tests/validation/package", "unit", False, ("Package.swift", "test_a.py", "tests/check.sh"),
        ([], [], False, ["test_a.py"]), id="swift-out-of-group",
    ),
    pytest.param(
        "pkg", "unit", False, ("tests/check.sh",),
        ([("sh", "pkg/tests/check.sh")], [], True, []), id="shell-leg-whole",
    ),
    pytest.param(
        "pkg", "unit", False, ("tests/unit/tool.py",),
        ([("script", "pkg/tests/unit/tool.py")], [], True, []), id="script-leg-whole",
    ),
    pytest.param(
        "pkg", "unit", True, ("tests/unit/test_u.py",),
        ([("py", "pkg")], [], True, ["tests/unit/test_u.py"]), id="group-pytest-whole",
    ),
    pytest.param(
        "pkg", "unit", False, ("tests/integration/unit/test_x.py",),
        ([("py", "pkg/tests/integration/unit")], ["--ignore=pkg/tests/integration"],
         False, ["tests/integration/unit/test_x.py"]), id="selected-only-under-ignore",
    ),
    pytest.param(
        "pkg", "unit", False, ("tests/integration/test_i.py",),
        ([], ["--ignore=pkg/tests/integration"], False, ["tests/integration/test_i.py"]),
        id="other-group-only",
    ),
    pytest.param(
        "pkg", "integration", False, ("test_a.py",),
        ([("py", "pkg")], [], True, ["test_a.py"]), id="unnamed-kinds-off",
    ),
    pytest.param(
        "pkg", "integration", True, ("test_a.py",),
        ([("py", "pkg")], [], False, ["test_a.py"]), id="unnamed-kinds-on",
    ),
    pytest.param(
        "pkg", "unit", True, ("test_u.py",),
        ([("py", "pkg")], [], True, ["test_u.py"]), id="unnamed-kinds-on-unit",
    ),
    pytest.param(
        "pkg", "unit", False,
        ("test_z.py", "a_test.py", "nested/a_test.py", "nested/deep/test_b.py", "nested/helper.py",
         "build/test_build.py", "node_modules/test_node.py", ".hidden/test_hidden.py",
         "nested/.hidden/test_nested.py", "__pycache__/test_cache.py", "cargo-target/test_cargo.py",
         ".build/test_swift.py", "dist/test_dist.py", "venv/test_venv.py"),
        ([("py", "pkg")], [], True,
         ["a_test.py", "nested/a_test.py", "nested/deep/test_b.py", "test_z.py"]), id="pytest-files-pruned-sorted",
    ),
])
def test_root_plan(zone_ports, tmp_path, rel, group, kinds, files, expected):
    fake_tree(zone_ports.files, tmp_path / rel, dict.fromkeys(files, ""))
    assert root_plan(tmp_path / rel, rel, group, kinds, ports=zone_ports) == expected


@pytest.mark.parametrize("rel,expected", [
    pytest.param("crates/atlas/tests/api", ([('cargo', 'crates/atlas', ('api',))], [], True, []), id="nested-cargo"),
])
def test_root_plan_nested_cargo(zone_ports, cargo_tree, rel, expected):
    assert root_plan(cargo_tree / rel, rel, "unit", False, ports=zone_ports) == expected


def test_root_plan_symlinked_root(zone_ports, tmp_path):
    fake_tree(zone_ports.files, tmp_path, {"lib/dan/test_a.py": ""})
    zone_ports.files.ensure_folder(tmp_path / "bin")
    zone_ports.files.symlink(tmp_path / "bin/dan", tmp_path / "lib/dan")
    result = root_plan(tmp_path / "bin/dan", "bin/dan", "unit", False, ports=zone_ports)
    assert result == ([("py", "lib/dan")], [], True, ["test_a.py"])
