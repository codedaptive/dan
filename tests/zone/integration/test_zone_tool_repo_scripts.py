# codechi:test zit
from dan.zone.plan import plan_tests

"""zone-tool test-one plans the scripts in tests/unit, tests/integration and tests/validation as the landing tool runs
them (D378, D386), and those in a path's own tests/<kind> folders the same way (D501). Checked on plan_tree; nothing
runs."""
import json
import sys

import pytest
from dan.paths.env_name import env_name

TU, TI, TV = "tests/unit/land-a.py", "tests/integration/land-flow.py", "tests/validation/land-docs.py"
ZU, ZI, ZV = "zone/tests/unit/land-unit.py", "zone/tests/integration/land-alpha.py", "zone/tests/validation/land-docs.py"
BODIES = {
    "zone/tests/integration/land-pytest-only.py": "import os\n\ndef test_x():\n    assert os.path\n",
    "zone/tests/integration/land-main.py": "def test_x():\n    assert True\n\nif __name__ == '__main__':\n    pass\n",
    "zone/tests/integration/land-exit.py": "import sys\n\ndef test_x():\n    assert True\n\nsys.exit(0)\n",
}


@pytest.mark.parametrize("rel,owned,group,runs,skipped", [
    (TU, True, "unit", [("script", TU)], []),
    (f"./{TU}", True, "unit", [("script", f"./{TU}")], []),
    (TI, False, "unit", [("script", TI)], []),
    (TI, True, "unit", [], [(TI, "integration")]),
    (TI, True, "integration", [("script", TI)], []),
    ("tests/name_of.py", True, "unit", [], [("tests/name_of.py", "helper")]),
    ("tests/unit/test_b.py", True, "unit", [("py", "tests/unit/test_b.py")], []),
    ("tests/unit/conftest.py", True, "unit", [], []),
    ("tests/unit", False, "unit", [("py", "tests/unit"), ("script", TU), ("sh", "tests/unit/c.sh")], []),
    ("tests/unit", False, "integration", [("py", "tests/unit")], [("tests/unit/c.sh", "unit"), (TU, "unit")]),
    ("tests", True, "unit", [("py", "tests"), ("script", TU), ("sh", "tests/zone-guard.sh"), ("sh", "tests/unit/c.sh")],
     [(TI, "integration"), (TV, "validation"), ("tests/run.sh", "run.sh")]),
    # #4069: under pytest a validation script's sys.exit(0) was INTERNALERROR and a FAIL record.
    (TV, False, "validation", [("script", TV)], []),
    (TV, True, "unit", [], [(TV, "validation")]),
    (TV, True, "validation", [("script", TV)], []),
    ("tests/validation", False, "validation", [("py", "tests/validation"), ("script", TV)], []),
    ("zone", True, "integration", [("py", "zone"), ("script", ZI), ("sh", "zone/tests/guard.sh")],
     [(ZU, "unit"), (ZV, "validation")]),
    ("zone", True, "unit", [("py", "zone"), ("script", ZU), ("sh", "zone/tests/guard.sh")],
     [(ZI, "integration"), (ZV, "validation")]),
    ("zone/tests", False, "integration", [("py", "zone/tests"), ("script", ZI), ("sh", "zone/tests/guard.sh")],
     [(ZU, "unit"), (ZV, "validation")]),
    ("zone/tests/integration", False, "integration", [("py", "zone/tests/integration"), ("script", ZI)], []),
    (ZI, True, "integration", [("script", ZI)], []),
    ("zone/tests/integration/land-pytest-only.py", True, "integration",
     [("py", "zone/tests/integration/land-pytest-only.py")], []),
    ("zone/tests/integration/land-main.py", True, "integration",
     [("script", "zone/tests/integration/land-main.py")], []),
    ("zone/tests/integration/land-exit.py", True, "integration",
     [("script", "zone/tests/integration/land-exit.py")], []),
    ("zone/integration/land-not-kind.py", False, "unit", [], [("zone/integration/land-not-kind.py", "helper")]),
    ("zone/sub", True, "integration", [("script", "zone/sub/tests/integration/land-deep.py")], []),
])
def test_plan(zone_ports, plan_tree, rel, owned, group, runs, skipped):
    if rel in BODIES:
        zone_ports.files.write_atomic(plan_tree / rel, BODIES[rel])
    assert plan_tests(plan_tree / rel, rel, owned, group, ports=zone_ports) == (runs, skipped)


@pytest.mark.parametrize("target,group,record_group,child_group,path_key,declared,root", [
    pytest.param("tests/integration/test_x.py", None, "integration", "integration", True, False, None, id="python-unset"),
    pytest.param("pkg/tests/integration/test_x.py", None, "integration", "integration", True, False, None, id="python-nested-unset"),
    pytest.param("tests/integration/test_x.py", "integration", "integration", "integration", False, False, None, id="python-integration"),
    pytest.param("crates/x/tests/stamp_tests", None, "integration", "integration", True, False, "main", id="rust-target-unset"),
    pytest.param("crates/x/tests/stamp_tests", None, "integration", "integration", True, True, "main", id="rust-target-declared"),
    pytest.param("crates/x/tests/stamp_tests/some_file.rs", "integration", "integration", "integration", False, False, "main", id="rust-file-integration"),
    pytest.param("crates/x/tests/stamp_tests/some_file.rs", None, "integration", "integration", True, True, "main", id="rust-module-declared"),
    pytest.param("crates/x/tests/stamp_tests/some_file.rs", None, "integration", "integration", True, True, "sibling", id="rust-sibling-root-declared"),
    pytest.param("tests/validation/x.rs", None, "unit", None, False, True, "validation-sibling", id="rust-validation-sibling-declared"),
    pytest.param("crates/x/tests/stamp_tests/a/mod.rs", None, "integration", "integration", True, True, "main", id="rust-nested-mod-declared"),
    pytest.param("crates/x/tests/stamp_tests/a/mod.rs", None, "integration", "integration", True, True, "sibling-nested", id="rust-sibling-nested-declared"),
    pytest.param("crates/x/tests/top.rs", None, "unit", None, False, True, "main", id="rust-outside-target-declared"),
    pytest.param("tests/unit", None, "unit", None, False, False, None, id="root-cargo-python-unit"),
    pytest.param("tests/integration", None, "integration", "integration", True, False, None, id="python-folder-unset"),
    pytest.param("tests/integration", "unit", "unit", None, False, False, None, id="python-folder-group-unit"),
    pytest.param("tests/zone/integration", None, "integration", "integration", True, False, None, id="python-folder-nested-unset"),
    pytest.param("pkg/tests/integration", None, "unit", None, False, False, None, id="python-folder-outside-tests"),
    pytest.param("tests/integration/run.sh", None, "integration", "integration", True, False, None, id="shell-unset"),
])
def test_dir_group_record(real_zone, target, group, record_group, child_group, path_key, declared, root):
    repo, env, run = real_zone
    if declared:
        env[env_name("CODETEAM_TEST_ONE_RUST_MODULES")] = "1"
    if group:
        env["GROUP"] = group
    if target == "tests/unit":
        (repo / "Makefile").write_text("test-one:\n\t@true\n")
        (repo / "Cargo.toml").write_text('[package]\nname = "x"\nversion = "0.1.0"\n')
        for kind, name in (("integration", "x"), ("unit", "y")):
            (repo / "tests" / kind).mkdir(parents=True)
            (repo / "tests" / kind / f"test_{name}.py").write_text(f"def test_{name}(): pass\n")
    elif target.startswith("crates/"):
        (repo / "Makefile").write_text("test-one:\n\t@true\n")
        (repo / "crates/x/tests/stamp_tests").mkdir(parents=True)
        (repo / "crates/x/Cargo.toml").write_text('[package]\nname = "x"\nversion = "0.1.0"\n')
        root_file = "crates/x/tests/stamp_tests.rs" if root in ("sibling", "sibling-nested") else "crates/x/tests/stamp_tests/main.rs"
        (repo / root_file).write_text("fn main() {}\n")
        if root != "sibling-nested":
            (repo / "crates/x/tests/stamp_tests/some_file.rs").write_text("fn sample() {}\n")
        (repo / "crates/x/tests/top.rs").write_text("fn sample() {}\n")
        if target.endswith("/a/mod.rs"):
            (repo / target).parent.mkdir(parents=True)
            (repo / target).write_text("fn sample() {}\n")
    elif root == "validation-sibling":
        (repo / "Makefile").write_text("test-one:\n\t@true\n")
        (repo / "Cargo.toml").write_text('[package]\nname = "x"\nversion = "0.1.0"\n')
        (repo / "tests/validation").mkdir(parents=True)
        (repo / "tests/validation.rs").write_text("fn main() {}\n")
        (repo / target).write_text("fn sample() {}\n")
    elif not (repo / target).suffix:
        (repo / target).mkdir(parents=True)
        (repo / target / "test_x.py").write_text("def test_x(): pass\n")
    else:
        (repo / target).parent.mkdir(parents=True)
        (repo / target).write_text("exit 0\n" if target.endswith(".sh") else "def test_x(): pass\n")
    program = ("import json, os; from pathlib import Path; "
               "Path('ran.json').write_text(json.dumps([os.getenv('CODETEAM_TEST_GROUP'), os.getenv('GROUP')])); "
               "print('1 passed in 0.01s')")
    result = run("test", "--scope", target, "--", sys.executable, "-c", program)
    assert result.returncode == 0, result.stdout + result.stderr
    record = json.loads(next(repo.glob(".test-record*.json")).read_text())
    assert record["group"] == record_group
    if path_key:
        assert f"test-group={record_group}" in record["key"].split()
    else:
        assert not any(word.startswith("test-group=") for word in record["key"].split())
    child_groups = json.loads((repo / "ran.json").read_text())
    if child_group:
        assert child_groups == [child_group, child_group]


@pytest.mark.parametrize("target,group,code", [
    pytest.param("tests/integration/test_x.py", None, 0, id="unset"),
    pytest.param("tests/integration/test_x.py", "unit", 5, id="unit-refused"),
    pytest.param("tests/integration/test_x.py", "integration", 0, id="integration"),
    pytest.param("crates/x/tests/stamp_tests", None, 5, id="rust-target-unset"),
])
def test_one_dir_group(real_zone, target, group, code):
    repo, env, run = real_zone
    if target.startswith("crates/"):
        (repo / "Makefile").write_text("test-one:\n\t@true\n")
        (repo / target).mkdir(parents=True)
        (repo / "crates/x/Cargo.toml").write_text('[package]\nname = "x"\nversion = "0.1.0"\n')
        (repo / target / "main.rs").write_text("fn main() {}\n")
    else:
        (repo / target).parent.mkdir(parents=True)
        (repo / target).write_text(
            "import os\nfrom pathlib import Path\ndef test_x():\n"
            "    Path('started').write_text('yes')\n"
            "    assert os.environ['CODETEAM_TEST_GROUP'] == 'integration'\n"
            "    assert os.environ['GROUP'] == 'integration'\n"
        )
    if group:
        env["GROUP"] = group
    result = run("test-one", target)
    assert result.returncode == code, result.stdout + result.stderr
    if code:
        assert any(line.startswith("REFUSED:") for line in result.stderr.splitlines())
        assert not (repo / "started").exists()
    else:
        assert (repo / "started").exists()
