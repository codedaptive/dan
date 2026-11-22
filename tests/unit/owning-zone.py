#!/opt/homebrew/bin/python3 -u
"""A test belongs to the longest matching owned entry."""
import fnmatch
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "share"))
from codeteam_owning_zone import owning_zone


def in_scope(path, entry):
    return entry in ("", ".") or path == entry or path.startswith(entry + "/") or fnmatch.fnmatchcase(path, entry)


def test_owning_zone():
    rows = [
        ("glob", {"whole": ["."], "tests": ["tests"], "pipeline": ["tests/unit/land-*.py"]},
         "tests/unit/land-a.py", "pipeline"),
        ("tie", {"first": ["tests"], "second": ["tests"]}, "tests/a.py", "first"),
        ("dot-empty", {"first": [""], "second": ["."]}, "x", "first"),
        ("longer", {"first": ["."], "second": ["x"]}, "x/a", "second"),
        ("no-owner", {"a": ["a"]}, "b/x", None),
    ]
    for case, zones, path, expected in rows:
        assert owning_zone(zones, path, in_scope) == expected, case


if __name__ == "__main__":
    test_owning_zone()
    print("all passed")
