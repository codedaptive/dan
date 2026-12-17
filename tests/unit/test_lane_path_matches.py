# codechi:test zit
import pytest

from dan.paths.patterns import generated_matches, lane_area, path_matches
from dan.paths.sparse import in_sparse, normalized_paths, uncovered_paths


@pytest.mark.parametrize('rel, pat, expected', [
    ('share/lane_walls.py', 'share/lane_walls.py', True),
    ('v2/tests/x.py', 'v2', True),
    ('v2x/a.py', 'v2', False),
    ('tests/unit/deep/x.py', 'tests/*.py', True),
    ('share/lane_walls.py', 'share/lane_*', True),
    ('docs/a.md', 'share/*', False),
    ('V2/x', 'v2', False),
    ('Share/Lane.py', 'share/*', False),
], ids=['exact', 'folder-prefix', 'not-folder-prefix', 'glob-crosses-slash',
        'glob-name', 'glob-non-match', 'folder-case', 'glob-case'])
def test_path_matches(rel, pat, expected):
    assert path_matches(rel, pat) == expected


@pytest.mark.parametrize("path,paths,expected", [
    ("a", [], False), ("a", ["."], True), ("a", [""], True), ("a", ["a"], True),
    ("a/b", ["a/"], True), ("ab", ["a"], False), ("A/b", ["a"], False), ("a", ["a/"], False),
])
def test_in_sparse(path, paths, expected):
    assert in_sparse(path, paths) is expected


def test_normalized_paths():
    assert normalized_paths([" b/x/ ", "a/", "b/x", " a "]) == ["b/x", "a"]


@pytest.mark.parametrize("folders,expected", [(False, ["a/x", "b", "missing"]), (True, ["b", "missing"])])
def test_uncovered_paths(folders, expected):
    paths = ["a/x", "a/y", "b", "lock", "missing"]
    recorded = {"a", "a/y", "lock", "missing"}
    assert uncovered_paths(paths, {"a"}, recorded, {"lock"}, recorded_folders=folders) == expected


def test_generated_matches():
    assert generated_matches("a/b/foo.txt", "*.txt")
    assert not generated_matches("a/b/foo.txt", "b")
    assert generated_matches("a/b/foo.txt", "a/b")


def test_lane_area():
    assert lane_area({"path": "/code/", "owns": ["tests/", "/db"]}) == ["code", "tests", "db"]
    assert lane_area({"path": ".", "owns": None}) == []
