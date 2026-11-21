import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "share"))
import codeteam_test_moves as tm

SHA = "a" * 40
OTHER_SHA = "b" * 40


def rename(old, new, status="R100"):
    return f":100644 100644 {SHA} {OTHER_SHA} {status}\0{old}\0{new}\0"


def modified(path, old_mode="100644", new_mode="100644"):
    return f":{old_mode} {new_mode} {SHA} {OTHER_SHA} M\0{path}\0"


@pytest.mark.parametrize("raw, changes, code, globs, expected", [
    (rename("tests/unit/test_x.py", "tests/integration/test_x.py"), {},
     ["tests/unit/test_x.py", "src/other.py", "tests/integration/test_x.py"], [],
     ([{"path": "tests/integration/test_x.py", "from": "tests/unit/test_x.py", "to": "tests/integration/test_x.py", "group": "integration"}], ["src/other.py"])),
    (rename("tests/unit/test_x.py", "tests/validation/test_x.py"), {},
     ["tests/unit/test_x.py", "src/other.py", "tests/validation/test_x.py"], [],
     ([{"path": "tests/validation/test_x.py", "from": "tests/unit/test_x.py", "to": "tests/validation/test_x.py", "group": "validation"}], ["src/other.py"])),
    (rename("tests/integration/test_x.py", "tests/unit/test_x.py"), {},
     ["tests/integration/test_x.py", "src/other.py", "tests/unit/test_x.py"], [],
     ([{"path": "tests/unit/test_x.py", "from": "tests/integration/test_x.py", "to": "tests/unit/test_x.py", "group": "unit"}], ["tests/integration/test_x.py", "src/other.py", "tests/unit/test_x.py"])),
    (rename("tests/unit/test_x.py", "tests/integration/validation/test_x.py"), {},
     ["tests/unit/test_x.py", "tests/integration/validation/test_x.py"], [],
     ([{"path": "tests/integration/validation/test_x.py", "from": "tests/unit/test_x.py", "to": "tests/integration/validation/test_x.py", "group": "validation"}], [])),
    (rename("tests/unit/test_x.py", "tests/integration/test_x.py", "R087"), {},
     ["tests/unit/test_x.py", "tests/integration/test_x.py"], [], ([], ["tests/unit/test_x.py", "tests/integration/test_x.py"])),
    (rename("tests/unit/x.py", "tests/integration/x.py"), {}, ["tests/unit/x.py", "tests/integration/x.py"], [], ([], ["tests/unit/x.py", "tests/integration/x.py"])),
    (rename("tests/unit/conftest.py", "tests/integration/conftest.py"), {}, ["tests/unit/conftest.py", "tests/integration/conftest.py"], [], ([], ["tests/unit/conftest.py", "tests/integration/conftest.py"])),
    (rename("tests/unit/helpers.py", "tests/integration/helpers.py"), {}, ["tests/unit/helpers.py", "tests/integration/helpers.py"], [], ([], ["tests/unit/helpers.py", "tests/integration/helpers.py"])),
    (rename("tests/unit/test_x.py", "tests/test_x.py"), {}, ["tests/unit/test_x.py", "tests/test_x.py"], [], ([], ["tests/unit/test_x.py", "tests/test_x.py"])),
    (rename("tests/unit/land-a.py", "tests/integration/land-a.py"), {}, ["tests/unit/land-a.py", "tests/integration/land-a.py"], ["tests/*/land-*.py"],
     ([{"path": "tests/integration/land-a.py", "from": "tests/unit/land-a.py", "to": "tests/integration/land-a.py", "group": "integration"}], [])),
    (rename("tests/unit/land-a.py", "tests/integration/land-a.py"), {}, ["tests/unit/land-a.py", "tests/integration/land-a.py"], [], ([], ["tests/unit/land-a.py", "tests/integration/land-a.py"])),
    (modified("tests/test_y.py"), {"tests/test_y.py": (['pytestmark = gate(os.environ.get("CODETEAM_TEST_GROUP") == "integration")'], ['if os.environ.get("CODETEAM_TEST_GROUP"): pass'])}, ["tests/test_y.py", "src/other.py"], [],
     ([{"path": "tests/test_y.py", "from": "tests/test_y.py", "to": "tests/test_y.py", "group": "integration"}], ["src/other.py"])),
    (modified("tests/test_y.py"), {"tests/test_y.py": (['pytestmark = gate(os.environ.get("CODETEAM_TEST_GROUP") == "integration")'], ['pytestmark = gate(os.environ.get("CODETEAM_TEST_GROUP") == "unit")'])}, ["tests/test_y.py"], [],
     ([{"path": "tests/test_y.py", "from": "tests/test_y.py", "to": "tests/test_y.py", "group": "integration"}], [])),
    (modified("tests/test_y.py"), {"tests/test_y.py": (['CODETEAM_TEST_GROUP == "integration"', 'assert result == 1'], [])}, ["tests/test_y.py"], [], ([], ["tests/test_y.py"])),
    (modified("tests/test_y.py"), {"tests/test_y.py": (['CODETEAM_TEST_GROUP == "integration"'], ['assert result == 1'])}, ["tests/test_y.py"], [], ([], ["tests/test_y.py"])),
    (modified("tests/test_y.py"), {"tests/test_y.py": (['CODETEAM_TEST_GROUP in ("integration", "validation")'], [])}, ["tests/test_y.py"], [], ([], ["tests/test_y.py"])),
    (modified("tests/unit/test_y.py"), {"tests/unit/test_y.py": (['CODETEAM_TEST_GROUP == "integration"'], [])}, ["tests/unit/test_y.py"], [], ([], ["tests/unit/test_y.py"])),
    (modified("tests/test_y.py", new_mode="100755"), {"tests/test_y.py": (['CODETEAM_TEST_GROUP == "integration"'], [])}, ["tests/test_y.py"], [], ([], ["tests/test_y.py"])),
    (modified("tests/helpers.py"), {"tests/helpers.py": (['CODETEAM_TEST_GROUP == "integration"'], [])}, ["tests/helpers.py"], [], ([], ["tests/helpers.py"])),
    (rename("tests/unit/test_x.py", "tests/integration/test_x.py", "C100"), {}, ["tests/integration/test_x.py"], [], ([], ["tests/integration/test_x.py"])),
    (rename("tests/unit/helpers.py", "tests/integration/test_x.py"), {}, ["tests/unit/helpers.py", "tests/integration/test_x.py"], [], ([], ["tests/unit/helpers.py", "tests/integration/test_x.py"])),
    (rename("tests/unit/test_x.py", "tests/integration/helpers.py"), {}, ["tests/unit/test_x.py", "tests/integration/helpers.py"], [], ([], ["tests/unit/test_x.py", "tests/integration/helpers.py"])),
    (modified("tests/test_y.py"), {"tests/test_y.py": ([], [])}, ["tests/test_y.py"], [], ([], ["tests/test_y.py"])),
    (modified("tests/test_y.py"), {"tests/test_y.py": (['CODETEAM_TEST_GROUP == "integration_extra"'], [])}, ["tests/test_y.py"], [], ([], ["tests/test_y.py"])),
], ids=["integration", "validation", "unit", "deepest", "inexact", "plain-file", "conftest", "helpers", "no-group",
        "glob", "no-glob", "marker-only", "added-group", "added-code", "removed-code", "two-groups", "group-folder",
        "mode-change", "non-test", "copy", "old-nontest", "new-nontest", "no-lines", "whole-word"])
def test_test_moves(raw, changes, code, globs, expected):
    assert tm.test_moves(raw, changes.__getitem__, code, **({"globs": globs} if globs else {})) == expected


def test_changed_lines_only_called_for_marker_candidates():
    calls = []
    rows = (rename("tests/unit/test_x.py", "tests/integration/test_x.py")
            + modified("tests/unit/test_y.py")
            + modified("tests/test_mode.py", new_mode="100755")
            + modified("tests/helpers.py")
            + modified("tests/test_candidate.py"))

    def changed_lines(path):
        calls.append(path)
        return {"tests/test_candidate.py": (['CODETEAM_TEST_GROUP == "integration"'], [])}[path]

    moves, code_left = tm.test_moves(rows, changed_lines, ["tests/test_candidate.py"])
    assert calls == ["tests/test_candidate.py"]
    assert moves == [
        {"path": "tests/integration/test_x.py", "from": "tests/unit/test_x.py", "to": "tests/integration/test_x.py", "group": "integration"},
        {"path": "tests/test_candidate.py", "from": "tests/test_candidate.py", "to": "tests/test_candidate.py", "group": "integration"},
    ]
    assert code_left == []
