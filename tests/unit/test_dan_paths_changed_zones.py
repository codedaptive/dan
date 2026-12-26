# codechi:test zut
import pytest

from dan.paths.changed_zones import changed_zones


@pytest.mark.parametrize(
    ("zones", "files", "docs", "expected"),
    [
        pytest.param({"a": ["lib"]}, ["lib/x.py"], (".md",), {"a"}, id="one-owner"),
        pytest.param({"a": ["lib"], "b": ["lib/dan"]}, ["lib/dan/x.py"], (".md",), {"b"}, id="longest"),
        pytest.param({"a": ["lib"], "b": ["lib"]}, ["lib/x.py"], (".md",), {"a", "b"}, id="tie"),
        pytest.param({"a": ["lib"]}, ["lib/readme.md"], (".md",), set(), id="docs"),
        pytest.param({"a": ["lib"]}, ["app/x.py"], (".md",), set(), id="unowned"),
        pytest.param({"a": ["lib"], "b": ["app"], "c": ["."], "d": [""]},
                     ["lib/x.py", "app/y.py", "other/z.py"], (".md",), {"a", "b", "c", "d"}, id="union"),
        pytest.param({"a": ["lib"]}, [], (".md",), set(), id="no-files"),
    ],
)
def test_changed_zones(zones, files, docs, expected):
    in_scope = lambda path, entry: entry in (".", "") or path == entry or path.startswith(entry + "/")
    assert changed_zones(zones, files, docs, in_scope) == expected
