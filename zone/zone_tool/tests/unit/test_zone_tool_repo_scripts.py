"""zone-tool test-one plans the scripts in tests/unit, tests/integration and tests/validation as the landing tool runs
them (D378, D386), and those in a path's own tests/<kind> folders the same way (D501). Checked on plan_tree; nothing
runs."""
import pytest

from zone_tool._pytest_args import _pytest_args

TU, TI, TV = "tests/unit/land-a.py", "tests/integration/land-flow.py", "tests/validation/land-docs.py"
ZU, ZI, ZV = "zone/tests/unit/land-unit.py", "zone/tests/integration/land-alpha.py", "zone/tests/validation/land-docs.py"


@pytest.mark.parametrize("rel,owned,group,runs,skipped", [
    (TU, True, "unit", [("script", TU)], []),
    (f"./{TU}", True, "unit", [("script", f"./{TU}")], []),
    (TI, False, "unit", [("script", TI)], []),
    (TI, True, "unit", [], [(TI, "integration")]),
    (TI, True, "integration", [("script", TI)], []),
    ("tests/name_of.py", True, "unit", [], []),
    ("tests/unit/test_b.py", True, "unit", [("py", "tests/unit/test_b.py")], []),
    ("tests/unit/conftest.py", True, "unit", [], []),
    ("tests/unit", False, "unit", [("py", "tests/unit"), ("script", TU), ("sh", "tests/unit/c.sh")], []),
    ("tests/unit", False, "integration", [("py", "tests/unit")], [("tests/unit/c.sh", "unit"), (TU, "unit")]),
    ("tests", True, "unit", [("py", "tests"), ("script", TU), ("sh", "tests/zone-guard.sh"), ("sh", "tests/unit/c.sh")],
     [(TI, "integration"), (TV, "validation"), ("tests/run.sh", "run.sh")]),
    # #4069: under pytest a validation script's sys.exit(0) was INTERNALERROR and a FAIL record.
    (TV, False, "validation", [("script", TV)], []),
    (TV, True, "unit", [], [(TV, "validation")]),
    (TV, True, "integration", [], [(TV, "validation")]),
    (TV, True, "validation", [("script", TV)], []),
    ("tests/validation", False, "validation", [("py", "tests/validation"), ("script", TV)], []),
    ("zone", True, "integration", [("py", "zone"), ("script", ZI), ("sh", "zone/tests/guard.sh")],
     [(ZU, "unit"), (ZV, "validation")]),
    ("zone", True, "unit", [("py", "zone"), ("script", ZU), ("sh", "zone/tests/guard.sh")],
     [(ZI, "integration"), (ZV, "validation")]),
    ("zone/tests", False, "integration", [("py", "zone/tests"), ("script", ZI), ("sh", "zone/tests/guard.sh")],
     [(ZU, "unit"), (ZV, "validation")]),
    ("zone/tests/integration", False, "integration", [("py", "zone/tests/integration"), ("script", ZI)], []),
    (ZI, False, "unit", [("script", ZI)], []),
    (ZI, True, "unit", [], [(ZI, "integration")]),
    (ZI, True, "integration", [("script", ZI)], []),
    # integration/ outside a tests folder is no kind folder; only the path's own tests folder counts, not a deeper one.
    ("zone/integration/land-not-kind.py", False, "unit", [("py", "zone/integration/land-not-kind.py")], []),
    ("zone/sub", True, "integration", [("script", "zone/sub/tests/integration/land-deep.py")], []),
])
def test_plan(zt, plan_tree, rel, owned, group, runs, skipped):
    assert zt._test_one_plan(plan_tree / rel, rel, owned, group) == (runs, skipped)


@pytest.mark.parametrize("value,words", [
    pytest.param("-k 'a", None, id="unbalanced-quote"),
    pytest.param('-k "a or b"', ["-k", "a or b"], id="quoted-expression"),
])
def test_pytest_args(value, words, capsys):
    runs = [("py", "x"), ("sh", "y")]
    if words is None:
        with pytest.raises(SystemExit) as exc:
            _pytest_args(runs, {"PYTEST_ARGS": value})
        assert exc.value.code == 2
        assert any(line.startswith("zone-tool test-one: PYTEST_ARGS does not parse as shell words")
                   for line in capsys.readouterr().err.splitlines())
    else:
        kept, _, actual_words = _pytest_args(runs, {"PYTEST_ARGS": value})
        assert kept == [("py", "x")]
        assert actual_words == words
