# codechi:test zut
"""Tests for paths still needing a request-folder widen."""

import pytest

from dan.model.errors import WujiRecordFault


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
def test_uncovered_paths(flow, tmp_path, paths, have, recorded, expected):
    flow.files.write_text(tmp_path / "Cargo.lock", "lock\n")
    flow.files.ensure_folder(tmp_path / "directory")
    result = flow.uncovered_paths(tmp_path, paths, have, recorded)
    assert result == expected


@pytest.mark.parametrize("record,corrupt", [
    pytest.param('{"kind":"request","zone":"a","work_order_paths":["a/order.txt"],'
                 '"needed_paths":["a/needed.txt"]}', False, id="recorded-in-cone"),
    pytest.param("not json", True, id="corrupt-record"),
])
def test_widen_folder_record(flow, tmp_path, record, corrupt):
    folder = tmp_path / "request"
    gitdir = tmp_path / "gitdir"
    flow.files.ensure_folder(folder)
    flow.files.ensure_folder(gitdir)
    flow.files.write_text(folder / ".git", f"gitdir: {gitdir}\n")
    flow.files.write_text(gitdir / "wuji-folder.json", record)
    flow.git.working(folder).branch = "refs/heads/req/a/request"
    flow.git.working(folder).sparse = ("a",)
    flow.wuji.initialize(tmp_path, "main", "integration", {"a": ["a"]})
    flow.wuji.request_folder(tmp_path, "a", "request", folder, ("a",))
    paths = ["a/order.txt", "a/needed.txt", "a/new.txt"]
    if corrupt:
        with pytest.raises(WujiRecordFault) as error:
            flow.widen_folder(folder, paths)
        assert error.value.path == gitdir / "wuji-folder.json"
    else:
        assert flow.widen_folder(folder, paths) == ("a/new.txt",)
        assert flow.wuji.needs == [(folder, "a/new.txt")]
