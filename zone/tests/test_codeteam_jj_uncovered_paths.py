"""Tests for paths still needing a request-folder widen."""

import pytest


@pytest.mark.parametrize("paths,have,recorded,expected", [
    pytest.param(["a/x", "other"], {"."}, [], [], id="whole-tree"),
    pytest.param(["a", "tools", "other"], {"a", "tools"}, [], ["other"], id="literal-have"),
    pytest.param(["a/x.txt"], {"a"}, ["a/x.txt"], [], id="recorded-in-cone"),
    pytest.param(["a/x.txt"], {"a"}, ["a"], [], id="recorded-folder-in-cone"),
    pytest.param(["a/b/x.txt"], {"a"}, ["a/b"], [], id="recorded-nested-folder"),
    pytest.param(["ab/x.txt"], {"ab"}, ["a"], ["ab/x.txt"], id="recorded-folder-prefix-boundary"),
    pytest.param(["a/x.txt"], {"a"}, [], ["a/x.txt"], id="unrecorded-in-cone"),
    pytest.param(["Cargo.lock"], {"a"}, ["Cargo.lock"], [], id="recorded-root-file"),
    pytest.param(["Cargo.lock"], {"a"}, [], ["Cargo.lock"], id="unrecorded-root-file"),
    pytest.param(["missing", "directory"], {"a"}, ["missing", "directory"],
                 ["missing", "directory"], id="non-file-root-names"),
    pytest.param(["b/x.txt"], {"a"}, ["b/x.txt"], ["b/x.txt"], id="outside-cone"),
    pytest.param(["  b/x.txt/ ", "c/", "b/x.txt", " c ", "a/x/"], {"a"}, [],
                 ["b/x.txt", "c", "a/x"], id="normalize-deduplicate-order"),
])
def test_uncovered_paths(load_share, tmp_path, paths, have, recorded, expected):
    (tmp_path / "Cargo.lock").write_text("lock\n")
    (tmp_path / "directory").mkdir()
    result = load_share("codeteam_jj_uncovered_paths.py").uncovered_paths(tmp_path, paths, have, recorded)
    assert result == expected
