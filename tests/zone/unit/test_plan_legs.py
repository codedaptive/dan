# codechi:test zut
import pytest

from dan.testing.zone import fake_tree
from dan.zone.plan_legs import plan_legs


@pytest.mark.parametrize("rel,owned,group,kinds,expected", [
    pytest.param("bin/dan", False, "unit", False, (
        [("py", "bin/dan")],
        [("bin/dan/contracts/integration/test_contract.py", "integration"),
         ("bin/dan/contracts/integration/program/test_program.py", "integration"),
         ("bin/dan/contracts/validation/test_contract.py", "validation"),
         ("bin/dan/integration/tests/test_flow.py", "integration")],
        ["--ignore=bin/dan/contracts/integration", "--ignore=bin/dan/contracts/validation",
         "--ignore=bin/dan/integration", "--ignore=bin/dan/landing/validation"],
    ), id="bin-dan-unit"),
    pytest.param("bin/dan", True, "integration", True, (
        [("py", "bin/dan"), ("py", "bin/dan/contracts/integration"), ("py", "bin/dan/integration")],
        [("bin/dan/contracts/validation/test_contract.py", "validation")],
        ["--ignore=bin/dan/contracts/integration", "--ignore=bin/dan/contracts/validation",
         "--ignore=bin/dan/integration", "--ignore=bin/dan/landing/validation"],
    ), id="bin-dan-integration"),
    pytest.param("pkg", False, "unit", False, (
        [("py", "pkg")], [("pkg/tests/integration/test_i.py", "integration"),
                          ("pkg/tests/validation/test_v.py", "validation")],
        ["--ignore=pkg/tests/integration", "--ignore=pkg/tests/validation"],
    ), id="folder-unit"),
    pytest.param("pkg", False, "integration", False, (
        [("py", "pkg"), ("py", "pkg/tests/integration")],
        [("pkg/tests/unit/test_u.py", "unit"), ("pkg/tests/validation/test_v.py", "validation")],
        ["--ignore=pkg/tests/integration", "--ignore=pkg/tests/unit", "--ignore=pkg/tests/validation"],
    ), id="folder-integration"),
    pytest.param("pkg/tests/test_plain.py", False, "unit", False,
                 ([("py", "pkg/tests/test_plain.py")], [], []), id="single-file"),
    pytest.param("pkg/tests/validation/test_v.py", True, "unit", True,
                 ([], [("pkg/tests/validation/test_v.py", "validation")], []), id="owned-other-kind"),
    pytest.param("pkg/tests/validation/test_v.py", False, "unit", False,
                 ([("py", "pkg/tests/validation/test_v.py")], [], []), id="unowned-other-kind"),
    pytest.param("shell/tests/check.sh", False, "unit", False,
                 ([("sh", "shell/tests/check.sh")], [], []), id="shell-file"),
])
def test_plan_legs(zone_ports, tmp_path, bin_dan_sources, rel, owned, group, kinds, expected):
    fake_tree(zone_ports.files, tmp_path, bin_dan_sources | dict.fromkeys((
        "pkg/tests/test_plain.py", "pkg/tests/unit/test_u.py", "pkg/tests/integration/test_i.py",
        "pkg/tests/validation/test_v.py", "shell/tests/check.sh",
    ), ""))
    assert plan_legs(tmp_path / rel, rel, owned, group, kinds, ports=zone_ports) == expected


@pytest.mark.parametrize("rel,owned,expected", [
    pytest.param("crates/atlas/tests/api", True, ([('cargo', 'crates/atlas', ('api',))], [], []), id="api-owned"),
    pytest.param("crates/atlas/tests/api", False, ([('cargo', 'crates/atlas', ('api',))], [], []), id="api-direct"),
    pytest.param("crates/atlas/tests", True, ([('cargo', 'crates/atlas', ('api', 'db', 'other'))], [], []), id="all-targets"),
    pytest.param("crates/atlas", True, ([], [], []), id="package-root"),
    pytest.param("crates/atlas/embedded", True, ([], [], []), id="own-manifest"),
    pytest.param("crates/atlas/tests/helpers", True, ([], [], []), id="rust-sources-no-target"),
    pytest.param("crates/atlas/tests/fixtures", True, ([], [], []), id="empty-fixtures"),
])
def test_plan_legs_nested_cargo(zone_ports, cargo_tree, rel, owned, expected):
    assert plan_legs(cargo_tree / rel, rel, owned, "unit", False, ports=zone_ports) == expected


@pytest.mark.parametrize("manifest,expected", [
    pytest.param('[package]\nname = "zz-root"\n', [("cargo", ".", ("api",))], id="root-package"),
    pytest.param('[workspace]\nmembers = ["crates/*"]\n', [], id="root-virtual-workspace"),
])
def test_plan_legs_root_cargo(zone_ports, tmp_path, manifest, expected):
    fake_tree(zone_ports.files, tmp_path, {
        "Cargo.toml": manifest, "Package.swift": "",
        "tests/api/main.rs": "#[test] fn api() {}", "tests/other.rs": "#[test] fn other() {}",
    })
    assert plan_legs(tmp_path / "tests/api", "tests/api", True, "unit", False, ports=zone_ports) == (
        expected, [], [])


def test_plan_legs_symlinked_root(zone_ports, tmp_path):
    fake_tree(zone_ports.files, tmp_path, {
        "lib/dan/test_a.py": "",
        "lib/dan/tests/integration/test_i.py": "",
    })
    zone_ports.files.ensure_folder(tmp_path / "bin")
    zone_ports.files.symlink(tmp_path / "bin/dan", tmp_path / "lib/dan")
    result = plan_legs(tmp_path / "bin/dan", "bin/dan", True, "unit", False, ports=zone_ports)
    assert result == (
        [("py", "lib/dan")],
        [("lib/dan/tests/integration/test_i.py", "integration")],
        ["--ignore=lib/dan/tests/integration"],
    )
