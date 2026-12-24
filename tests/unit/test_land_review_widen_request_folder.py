# codechi:test zit
"""Unit contracts for widening a request folder on use."""

from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from dan.landing.folders import widen
from dan.model.errors import JjError
from dan.testing.landing_jobs import isolate
from dan.testing.landing_review import review_ports  # noqa: F401


@pytest.fixture
def setup(ports, monkeypatch):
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

    monkeypatch.setattr(widen, "request_folder_target", target)
    ports.ccwuji_folder_retry = lambda attempt, what: attempt()
    ports.workflow.sparse_list = sparse_list
    ports.workflow.widen_folder = widen_folder
    return SimpleNamespace(rec=rec, team=team, target=target, calls=calls, current=current)


def test_missing_root_file_is_added_and_record_saved(ports, setup):
    added = widen.widen_request_folder(ports, setup.team, setup.rec)

    assert added == ("tao.toml",)
    assert setup.calls == [(("tao.toml",), "/request/tree")]
    setup.target.assert_called_once_with(ports, setup.team, setup.rec)
    assert setup.rec["paths"] == ["app", "README.md", "tao.toml"]
    setup.team.save_wo.assert_called_once_with(setup.rec)


def test_unchanged_target_and_folder_neither_set_nor_save(ports, setup):
    setup.target.return_value = ["app", "README.md"]

    assert widen.widen_request_folder(ports, setup.team, setup.rec) == ()
    assert setup.calls == []
    setup.team.save_wo.assert_not_called()


def test_land_records_new_child_even_when_parent_is_checked_out(ports, setup):
    setup.target.return_value = ["app", "app/x"]
    widen.widen_request_folder(ports, setup.team, setup.rec)
    assert setup.calls == [(("app/x",), "/request/tree")]


def test_stale_record_is_saved_without_setting_existing_path(ports, setup):
    setup.current.append("tao.toml")

    assert widen.widen_request_folder(ports, setup.team, setup.rec) == ()
    assert setup.calls == []
    assert setup.rec["paths"] == ["app", "README.md", "tao.toml"]
    setup.team.save_wo.assert_called_once_with(setup.rec)


def test_sparse_set_failure_propagates_without_saving(ports, setup, monkeypatch):
    monkeypatch.setattr(ports.workflow, "widen_folder", Mock(side_effect=JjError("set failed")))
    with pytest.raises(JjError, match="set failed"):
        widen.widen_request_folder(ports, setup.team, setup.rec)
    setup.team.save_wo.assert_not_called()
    assert setup.rec["paths"] == ["app", "README.md"]


def test_widen_request_waits_for_busy_folder(ports, setup, monkeypatch):
    # The first try adds conftest.py, then its need for tao.toml meets the busy lock; the retry adds tao.toml. The
    # widen reports both.
    error = JjError("ccwuji folder busy")
    error.answer = {
        "verb": "folder",
        "ok": False,
        "outcome": "busy",
        "exit": 4,
        "lines": ["the lock /repo/.git/wuji/locks/folders.lock is held by pid 4242"],
    }
    setup.target.return_value = ["app", "README.md", "conftest.py", "tao.toml"]

    def first(*args, **kwargs):
        setup.current.append("conftest.py")
        raise error

    def second(*args, **kwargs):
        setup.current.append("tao.toml")
        return ("tao.toml",)

    tries = iter([first, second])
    calls = Mock(side_effect=lambda *args, **kwargs: next(tries)(*args, **kwargs))
    monkeypatch.setattr(ports.workflow, "widen_folder", calls)

    def retry(attempt, what):
        try:
            attempt()
        except JjError as caught:
            assert caught is error
            ports.clock.sleep(2)
            return attempt()

    ports.ccwuji_folder_retry = retry
    result = widen.widen_request_folder(ports, setup.team, setup.rec)
    assert result == ("conftest.py", "tao.toml")
    assert calls.call_count == 2 and ports.clock.monotonic() == 2
    assert all(call.kwargs == {"wait": False} for call in calls.call_args_list)
    assert setup.rec["paths"] == ["app", "README.md", "conftest.py", "tao.toml"]
    setup.team.save_wo.assert_called_once_with(setup.rec)


@pytest.fixture(autouse=True)
def isolate_jobs(monkeypatch):
    isolate(monkeypatch, widen, 'ccwuji_folder_retry', 'git', 'zone_folder_paths')
