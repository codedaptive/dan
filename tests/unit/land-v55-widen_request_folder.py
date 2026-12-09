"""Unit contracts for widening a request folder on use."""
import importlib
import sys
from types import SimpleNamespace
from unittest.mock import Mock, sentinel

import pytest


cl = importlib.import_module("land-v55-setup").load_entry("cl_widen_request_folder_unit")


@pytest.fixture
def setup(monkeypatch):
    rec = {"zone": "app", "tree": "/request/tree", "workspace": "rwt-ticket", "paths": ["app", "README.md"]}
    team = SimpleNamespace(save_wo=Mock(), manifest=None)
    target = Mock(return_value=["app", "README.md", "tao.toml"])
    calls = []
    current = ["app", "README.md"]

    def jj(args, cwd, config, run):
        calls.append((args, cwd, config))
        if args == ["--version"]:
            return SimpleNamespace(stdout="jj 0.47.1\n")
        if "sparse" in args and "list" in args:
            return SimpleNamespace(stdout="\n".join(current) + "\n")
        if args[:2] == ["sparse", "set"]:
            current.extend(args[3::2])
            return SimpleNamespace(stdout="")
        raise AssertionError(f"unexpected jj call: {args}")

    monkeypatch.setattr(cl, "zone_folder_paths", target)
    monkeypatch.setattr(cl.codeteam_jj, "_jj", jj)
    return SimpleNamespace(rec=rec, team=team, target=target, calls=calls, current=current)


def sparse_sets(setup):
    return [(args, cwd, cfg) for args, cwd, cfg in setup.calls if args[:2] == ["sparse", "set"]]


def test_missing_root_file_is_added_and_record_saved(setup):
    added = cl.widen_request_folder(setup.team, setup.rec, sentinel.cfg)

    assert added == ("tao.toml",)
    assert sparse_sets(setup) == [(["sparse", "set", "--add", "tao.toml"], "/request/tree", sentinel.cfg)]
    setup.target.assert_called_once_with(setup.team, "app", ["app", "README.md"], at="rwt-ticket@")
    assert setup.rec["paths"] == ["app", "README.md", "tao.toml"]
    setup.team.save_wo.assert_called_once_with(setup.rec)


def test_unchanged_target_and_folder_neither_set_nor_save(setup):
    setup.target.return_value = ["app", "README.md"]

    assert cl.widen_request_folder(setup.team, setup.rec, sentinel.cfg) == ()
    assert sparse_sets(setup) == []
    setup.team.save_wo.assert_not_called()


def test_stale_record_is_saved_without_setting_existing_path(setup):
    setup.current.append("tao.toml")

    assert cl.widen_request_folder(setup.team, setup.rec, sentinel.cfg) == ()
    assert sparse_sets(setup) == []
    assert setup.rec["paths"] == ["app", "README.md", "tao.toml"]
    setup.team.save_wo.assert_called_once_with(setup.rec)


def test_sparse_set_failure_propagates_without_saving(setup, monkeypatch):
    jj = cl.codeteam_jj._jj

    def failing_jj(args, cwd, config, run):
        if args[:2] == ["sparse", "set"]:
            raise cl.codeteam_jj.JjError("set failed")
        return jj(args, cwd, config, run)

    monkeypatch.setattr(cl.codeteam_jj, "_jj", failing_jj)
    with pytest.raises(cl.codeteam_jj.JjError, match="set failed"):
        cl.widen_request_folder(setup.team, setup.rec, sentinel.cfg)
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
        result = cl.widen_request_folder(setup.team, setup.rec, sentinel.cfg)
    except cl.codeteam_jj.JjError as exc:
        result = exc
    assert result == ("conftest.py", "tao.toml")
    assert calls.call_count == 2 and sleep.call_count == 1
    assert setup.rec["paths"] == ["app", "README.md", "conftest.py", "tao.toml"]
    setup.team.save_wo.assert_called_once_with(setup.rec)


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q"]))
