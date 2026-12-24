# codechi:test zit
"""A test belongs to the longest matching owned entry."""
from dan.paths.owners import longest_owners, owning_zone
from dan.paths.patterns import path_matches


def in_scope(path, entry):
    return entry in ("", ".") or path_matches(path, entry)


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


def test_longest_owners():
    zones = {"all": ["."], "a": ["src"], "b": ["src"], "other": ["srcx"]}
    assert longest_owners(zones, "src/file", in_scope) == {"a", "b"}
    assert longest_owners({"z": ["src"]}, "srcx", in_scope) == set()
