"""Unit contracts for widening a request folder on use."""
import importlib
import sys
from types import SimpleNamespace
from unittest.mock import Mock

import pytest


cl = importlib.import_module("land-v55-setup").load_entry("cl_widen_request_folder_unit")


@pytest.fixture
def setup(monkeypatch):
    rec = {"zone": "app", "tree": "/request/tree", "workspace": "rwt-ticket", "paths": ["app", "README.md"]}
    team = SimpleNamespace(save_wo=Mock(), manifest=None)
    target = Mock(return_value=["app", "README.md", "tao.toml"])
    calls = []
    current = ["app", "README.md"]

    def sparse_list(tree):
        return list(current)

    # Records every call with the paths it was handed, so a call with nothing to add shows.
    def widen_folder(tree, paths, **kwargs):
        calls.append((tuple(paths), tree))
        added = tuple(path for path in paths if path not in current)
        current.extend(added)
        return added

    monkeypatch.setattr(cl, "request_folder_target", target)
    monkeypatch.setattr(cl.codeteam_jj, "sparse_list", sparse_list)
    monkeypatch.setattr(cl.codeteam_jj, "widen_folder", widen_folder)
    return SimpleNamespace(rec=rec, team=team, target=target, calls=calls, current=current)


def sparse_sets(setup):
    return setup.calls


def test_missing_root_file_is_added_and_record_saved(setup):
    added = cl.widen_request_folder(setup.team, setup.rec)

    assert added == ("tao.toml",)
    assert sparse_sets(setup) == [(("tao.toml",), "/request/tree")]
    setup.target.assert_called_once_with(setup.team, setup.rec)
    assert setup.rec["paths"] == ["app", "README.md", "tao.toml"]
    setup.team.save_wo.assert_called_once_with(setup.rec)


def test_unchanged_target_and_folder_neither_set_nor_save(setup):
    setup.target.return_value = ["app", "README.md"]

    assert cl.widen_request_folder(setup.team, setup.rec) == ()
    assert sparse_sets(setup) == []
    setup.team.save_wo.assert_not_called()


def test_land_records_new_child_even_when_parent_is_checked_out(setup):
    setup.target.return_value = ["app", "app/x"]
    cl.widen_request_folder(setup.team, setup.rec)
    assert sparse_sets(setup) == [(("app/x",), "/request/tree")]


def test_stale_record_is_saved_without_setting_existing_path(setup):
    setup.current.append("tao.toml")

    assert cl.widen_request_folder(setup.team, setup.rec) == ()
    assert sparse_sets(setup) == []
    assert setup.rec["paths"] == ["app", "README.md", "tao.toml"]
    setup.team.save_wo.assert_called_once_with(setup.rec)


def test_sparse_set_failure_propagates_without_saving(setup, monkeypatch):
    monkeypatch.setattr(cl.codeteam_jj, "widen_folder", Mock(side_effect=cl.codeteam_jj.JjError("set failed")))
    with pytest.raises(cl.codeteam_jj.JjError, match="set failed"):
        cl.widen_request_folder(setup.team, setup.rec)
    setup.team.save_wo.assert_not_called()
    assert setup.rec["paths"] == ["app", "README.md"]


def test_widen_request_waits_for_busy_folder(setup, monkeypatch):
    # The first try adds conftest.py, then its need for tao.toml meets the busy lock; the retry adds tao.toml. The
    # widen reports both.
    error = cl.codeteam_jj.JjError("ccwuji folder busy")
    error.answer = {"verb": "folder", "ok": False, "outcome": "busy", "exit": 4,
                    "lines": ["the lock /repo/.git/wuji/locks/folders.lock is held by pid 4242"]}
    setup.target.return_value = ["app", "README.md", "conftest.py", "tao.toml"]

    def first(*args, **kwargs):
        setup.current.append("conftest.py")
        raise error

    def second(*args, **kwargs):
        setup.current.append("tao.toml")
        return ("tao.toml",)

    tries = iter([first, second])
    calls = Mock(side_effect=lambda *args, **kwargs: next(tries)(*args, **kwargs))
    sleep = Mock()
    monkeypatch.setattr(cl.codeteam_jj, "widen_folder", calls)
    monkeypatch.setattr(cl, "time", SimpleNamespace(sleep=sleep))
    try:
        result = cl.widen_request_folder(setup.team, setup.rec)
    except cl.codeteam_jj.JjError as exc:
        result = exc
    assert result == ("conftest.py", "tao.toml")
    assert calls.call_count == 2 and sleep.call_count == 1
    assert setup.rec["paths"] == ["app", "README.md", "conftest.py", "tao.toml"]
    setup.team.save_wo.assert_called_once_with(setup.rec)


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q"]))
