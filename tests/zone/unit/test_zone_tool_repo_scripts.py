# codechi:test zit
from dan.zone.plan import plan_tests

"""zone-tool test-one plans the scripts in tests/unit, tests/integration and tests/validation as the landing tool runs
them (D378, D386), and those in a path's own tests/<kind> folders the same way (D501). Checked on plan_tree; nothing
runs."""
import pytest

TU, TI, TV = "tests/unit/land-a.py", "tests/integration/land-flow.py", "tests/validation/land-docs.py"
ZU, ZI, ZV = "zone/tests/unit/land-unit.py", "zone/tests/integration/land-alpha.py", "zone/tests/validation/land-docs.py"
BODIES = {
    "test_top.py": "def test_x():\n    pass\n",
    "top_test.py": "def test_x():\n    pass\n",
    ".hidden/test_h.py": "def test_x():\n    pass\n",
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
    ("tests/name_of.py", True, "unit", [], []),
    ("test_top.py", True, "unit", [("py", "test_top.py")], []),
    ("top_test.py", True, "unit", [("py", "top_test.py")], []),
    ("pkgbuild/build/test_b.py", True, "unit", [("py", "pkgbuild/build/test_b.py")], []),
    (".hidden/test_h.py", True, "unit", [("py", ".hidden/test_h.py")], []),
    ("tests/unit/test_b.py", True, "unit", [("py", "tests/unit/test_b.py")], []),
    ("tests/unit/conftest.py", True, "unit", [], []),
    ("tests/unit", False, "unit", [("py", "tests/unit"), ("script", TU), ("sh", "tests/unit/c.sh")], []),
    ("tests/unit", False, "integration", [("py", "tests/unit")], [("tests/unit/c.sh", "unit"), (TU, "unit")]),
    ("tests", True, "unit", [("py", "tests"), ("script", TU), ("sh", "tests/zone-guard.sh"), ("sh", "tests/unit/c.sh")],
     [(TI, "integration"), (TV, "validation"), ("tests/run.sh", "run.sh")]),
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
    ("zone/integration/land-not-kind.py", False, "unit", [("py", "zone/integration/land-not-kind.py")], []),
    ("zone/sub", True, "integration", [("script", "zone/sub/tests/integration/land-deep.py")], []),
    ("pkgbuild", False, "unit", [], []),
    pytest.param("pkg/tests/integration", True, "unit", [], [
        ("pkg/tests/integration/test_a.py", "integration"),
        ("pkg/tests/integration/sub/test_b.py", "integration"),
    ], id="pin_owned_other_kind"),
])
def test_plan(zone_ports, plan_tree, rel, owned, group, runs, skipped):
    if rel == "pkg/tests/integration":
        from dan.testing.zone import fake_tree
        fake_tree(zone_ports.files, plan_tree / rel, dict.fromkeys((
            "test_a.py", "sub/test_b.py", ".hidden/test_h.py", "__pycache__/test_c.py", "notes.txt",
        ), ""))
    if rel in BODIES:
        zone_ports.files.ensure_folder((plan_tree / rel).parent)
        zone_ports.files.write_atomic(plan_tree / rel, BODIES[rel])
    assert plan_tests(plan_tree / rel, rel, owned, group, ports=zone_ports) == (runs, skipped)
