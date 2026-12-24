# codechi:test zit
import json

import pytest
from dan.model.process import Result
from dan.zone.cmd_test_run import cmd_test
from dan.zone.package_of import package_of
from dan.zone.plan import plan_tests
from dan.zone.record_path import record_path
from dan.zone.scope_dirs import scope_dirs


@pytest.fixture
def package_tree(zone_ports):
    p = zone_ports
    root = p.cwd
    p.env = {"ZONE_SCOPE_ALWAYS": "scripts"}
    p.files.ensure_folder(root / ".git")
    files = {
        "Kit/Package.swift": (
            '// swift-tools-version: 5.9\nimport PackageDescription\n'
            'let package = Package(name: "Kit", targets: [.target(name: "Kit"),\n'
            '.testTarget(name: "KitTests", dependencies: ["Kit"], path: "Tests/KitTests"),\n'
            '.testTarget(name: "KitIntegrationTests", dependencies: ["Kit"], '
            'path: "Tests/Integration/KitIntegrationTests")])\n'
        ),
        "Kit/Sources/Kit/kit.swift": "public let kit = 1\n",
        "Kit/Catalog/pyproject.toml": '[project]\nname = "catalog"\nversion = "1.0.0"\n',
        "Kit/Catalog/tests/test_catalog.py": "def test_catalog(): pass\n",
        "Kit/Catalog/catalog.py": "value = 1\n",
    }
    for name, text in files.items():
        p.files.ensure_folder((root / name).parent)
        p.files.write_atomic(root / name, text)
        p.git.working(str(root)).files[name] = text.encode()
    p.git.stage(str(root))
    p.git.commit(str(root), "initial")
    p.proc.programs["sh"] = lambda call: (0, Result(0, (call.argv[-1] + "\n").encode()))
    p.proc.programs["mark"] = lambda call: (0, Result(0))
    return p


@pytest.mark.parametrize("scope,standalone,result,code,manifest", [
    pytest.param("Kit/Catalog", False, "PASS", 0, None, id="python-child-no-swift-gate"),
    pytest.param("Standalone", True, "FAIL", 1, "Standalone/Package.swift", id="standalone-swift-gated"),
    pytest.param("Kit", False, "FAIL", 1, "Kit/Package.swift", id="swift-parent-gated"),
    pytest.param("Kit/Sources/Kit", False, "FAIL", 1, "Kit/Package.swift", id="swift-source-gated"),
])
def test_cmd_test_integration(package_tree, scope, standalone, result, code, manifest):
    p = package_tree
    p.env["GROUP"] = "integration"
    if standalone:
        p.files.ensure_folder(p.cwd / "Standalone")
        p.files.write_atomic(p.cwd / "Standalone/Package.swift", p.files.read_text(p.cwd / "Kit/Package.swift"))
    output = "Executed 0 tests, with 0 failures (0 unexpected) in 0.000 (0.000) seconds"
    status = cmd_test(["--key", "k", "--scope", scope, "--", "sh", "-c", 'printf "%s\\n" "$1"', "sh", output], ports=p)
    record = json.loads(p.files.read_text(record_path(p.cwd, "k")))
    assert (record["result"], record["exit"]) == (result, code)
    assert status == code
    if manifest:
        assert manifest in record["reason"]


@pytest.mark.parametrize("scope,expected", [
    pytest.param("Kit/Catalog", ["Kit/Catalog", "scripts"], id="python-child"),
    pytest.param("Kit", ["Kit", "Kit/Tests/Integration/KitIntegrationTests", "Kit/Tests/KitTests", "scripts"],
                 id="swift-parent"),
])
def test_scope_dirs(package_tree, scope, expected):
    assert scope_dirs(package_tree.cwd, scope, ports=package_tree) == expected


@pytest.mark.parametrize("scope,expected", [
    pytest.param("Kit/Catalog/tests", "Kit/Catalog", id="python-child"),
    pytest.param("Kit/Sources/Kit", "Kit", id="swift-parent"),
])
def test_read_scope_root(package_tree, scope, expected):
    from dan.zone.read_scope_root import read_scope_root

    assert read_scope_root(package_tree.cwd, scope, ports=package_tree) == package_tree.files.resolve(package_tree.cwd / expected)


@pytest.mark.parametrize("scope,expected", [
    pytest.param("Kit/Catalog", "Kit", id="python-child-still-swift-parent"),
])
def test_package_of(package_tree, scope, expected):
    assert package_of(package_tree.cwd, scope, ports=package_tree) == package_tree.files.resolve(package_tree.cwd / expected)


@pytest.mark.parametrize("scope,expected", [
    pytest.param("Kit/Catalog", ("py", "Kit/Catalog"), id="python-child-unit"),
])
def test_plan_tests(package_tree, scope, expected):
    runs, _ = plan_tests(package_tree.cwd / scope, scope, owned=True, group="unit", ports=package_tree)
    assert expected in runs


@pytest.mark.parametrize("changed,should_run", [
    pytest.param("Kit/Sources/Kit/kit.swift", False, id="parent-source-does-not-invalidate"),
    pytest.param("Kit/Catalog/catalog.py", True, id="child-source-invalidates"),
])
def test_cmd_test_cached(package_tree, changed, should_run):
    p = package_tree
    args = ["--cached", "--key", "k", "--scope", "Kit/Catalog", "--", "mark"]
    count = len(p.proc.processes)
    assert cmd_test(args, ports=p) == 0
    assert len(p.proc.processes) == count + 1
    p.files.write_atomic(p.cwd / changed, "changed\n")
    p.git.working(str(p.cwd)).files[changed] = b"changed\n"
    p.git.stage(str(p.cwd))
    p.git.commit(str(p.cwd), "edit")
    count = len(p.proc.processes)
    assert cmd_test(args, ports=p) == 0
    assert len(p.proc.processes) == count + int(should_run)
