"""Unit contracts for zone-folder widening and seeding."""
import importlib
import sys
from contextlib import contextmanager, nullcontext
from types import SimpleNamespace
from unittest.mock import Mock, sentinel

import pytest


cl = importlib.import_module("land-v55-setup").load_entry("cl_v55_ensure_zone_folder_unit")


class FakePath:
    def __init__(self, exists=False, parent=None):
        self.present = exists
        self.parent = parent
        self.children = {}
        self.mkdir = Mock()

    def __truediv__(self, name):
        return self.children.setdefault(name, FakePath(parent=self))

    def exists(self):
        return self.present

    def is_dir(self):
        return self.present


@pytest.fixture
def setup(monkeypatch):
    root = FakePath()
    folder = root / "zwt" / "app"
    team = SimpleNamespace(root=root, repo=FakePath(), m={"base": "main"})
    events = []

    @contextmanager
    def exclusive(path):
        events.append("flock")
        try:
            yield
        finally:
            events.append("exit")

    seed = Mock(side_effect=lambda *args, **kwargs: events.append("seed"))
    add = Mock(side_effect=lambda *args, **kwargs: events.append("add"))
    monkeypatch.setattr(cl.codeteam_jj, "_exclusive", exclusive)
    prepare = Mock(side_effect=lambda *args: events.append("prepare"))
    monkeypatch.setattr(cl, "prepare", prepare)
    monkeypatch.setattr(cl, "seed_folder", seed)
    monkeypatch.setattr(cl, "git", Mock(return_value=SimpleNamespace(returncode=0)))
    monkeypatch.setattr(cl, "zone_folder_paths", Mock(return_value=["app"]))
    calls = []
    current = ["app"]

    def jj(args, cwd, config, run):
        calls.append((list(args), cwd, config))
        if "sparse" in args and "set" in args:
            events.append("set")
        output = "jj 0.47.1\n" if "--version" in args else "\n".join(current)
        return SimpleNamespace(stdout=output)

    class ZitLock:
        def __enter__(self):
            events.append("zit-enter")

        def __exit__(self, *args):
            events.append("zit-exit")

    zit = Mock(side_effect=lambda *args, **kwargs: ZitLock())
    monkeypatch.setattr(cl.codeteam_jj, "_jj", jj)
    monkeypatch.setattr(cl.codeteam_jj, "zit_lock", zit)
    monkeypatch.setattr(cl.codeteam_jj, "add_zone_folder", add)
    monkeypatch.setattr(cl, "nullcontext", nullcontext)
    monkeypatch.setattr(cl, "codeteam_tm", SimpleNamespace(build_dirs=Mock(), exclude=Mock(side_effect=lambda *args: events.append("exclude"))))
    return SimpleNamespace(team=team, folder=folder, seed=seed, add=add, prepare=prepare, events=events,
                           calls=calls, current=current, zit=zit)


def test_existing_zone_is_seeded_and_returns_folder_and_bookmark(setup):
    setup.folder.present = True

    folder, bookmark = cl.ensure_zone_folder(setup.team, "app", sentinel.cfg)

    assert folder is setup.folder
    assert bookmark == "zone/app"
    setup.seed.assert_called_once_with(setup.team, setup.folder)
    setup.add.assert_not_called()
    setup.prepare.assert_called_once_with(setup.team, setup.folder)
    assert setup.events.index("exit") < setup.events.index("prepare") < setup.events.index("seed")


def test_missing_zone_is_seeded_after_lock_exit(setup):
    folder, bookmark = cl.ensure_zone_folder(setup.team, "app", sentinel.cfg)

    assert folder is setup.folder
    assert bookmark == "zone/app"
    setup.seed.assert_called_once_with(setup.team, setup.folder)
    setup.prepare.assert_called_once_with(setup.team, setup.folder)
    assert setup.events == ["flock", "add", "exit", "prepare", "exclude", "seed"]
    setup.add.assert_called_once()
    setup.zit.assert_not_called()
    assert setup.calls == []


@pytest.mark.parametrize("existing", [True, False], ids=["existing", "new"])
def test_zone_paths_are_resolved_outside_locks_and_applied(setup, monkeypatch, existing):
    setup.folder.present = existing
    landing_lock = Mock()
    monkeypatch.setattr(cl, "Lock", landing_lock)
    cl.zone_folder_paths.side_effect = lambda *args: (setup.events.append("paths") or
                                                      ["app", "tao.toml", "tests/unit/conftest.py"])

    assert cl.ensure_zone_folder(setup.team, "app", sentinel.cfg) == (setup.folder, "zone/app")
    cl.zone_folder_paths.assert_called_once_with(setup.team, "app")
    landing_lock.assert_not_called()
    if existing:
        sets = [(args, cwd, config) for args, cwd, config in setup.calls if "sparse" in args and "set" in args]
        assert sets == [(["sparse", "set", "--add", "tao.toml", "--add", "tests/unit/conftest.py"],
                         setup.folder, sentinel.cfg)]
        assert (setup.events.index("flock") < setup.events.index("zit-enter") < setup.events.index("set")
                < setup.events.index("zit-exit") < setup.events.index("exit"))
        setup.zit.assert_called_once_with(setup.team.repo, "zone/app", lock=cl.try_exclusive)
    else:
        assert setup.add.call_count == 1
        assert setup.add.call_args.args[:5] == (setup.team.repo, setup.folder, "zwt-app", "zone/app",
                                               ["app", "tao.toml", "tests/unit/conftest.py"])
    paths = setup.events.index("paths")
    assert paths < setup.events.index("flock") or paths > setup.events.index("exit")
    if existing:
        assert paths < setup.events.index("zit-enter") or paths > setup.events.index("zit-exit")


def test_busy_zit_lock_skips_widen_and_still_seeds(setup, capsys):
    setup.folder.present = True
    setup.zit.side_effect = BlockingIOError()
    assert cl.ensure_zone_folder(setup.team, "app", sentinel.cfg) == (setup.folder, "zone/app")
    assert setup.calls == []
    setup.seed.assert_called_once_with(setup.team, setup.folder)
    setup.zit.assert_called_once_with(setup.team.repo, "zone/app", lock=cl.try_exclusive)
    assert capsys.readouterr().err == ""


@pytest.mark.parametrize("failure, reason", [("jj", ": list failed"), ("paths", ""), ("walk-jj", ": file list failed")],
                         ids=["jj-error", "path-error", "walk-jj-error"])
def test_widen_error_is_reported_and_folder_still_seeded(setup, monkeypatch, capsys, failure, reason):
    setup.folder.present = True
    if failure == "jj":
        def jj(args, cwd, config, run):
            if "sparse" in args and "list" in args:
                raise cl.codeteam_jj.JjError("list failed")
            return SimpleNamespace(stdout="jj 0.47.1\n")
        monkeypatch.setattr(cl.codeteam_jj, "_jj", jj)
    elif failure == "walk-jj":
        cl.zone_folder_paths.side_effect = cl.codeteam_jj.JjError("file list failed")
    else:
        cl.zone_folder_paths.side_effect = SystemExit(2)
    assert cl.ensure_zone_folder(setup.team, "app", sentinel.cfg) == (setup.folder, "zone/app")
    lines = capsys.readouterr().err.splitlines()
    assert len(lines) == 1 and lines[0].startswith("zone folder app not widened" + reason)
    setup.seed.assert_called_once_with(setup.team, setup.folder)


@pytest.mark.parametrize("case", ["existing-wait", "new-wait", "existing-default", "existing-wait-other"])
def test_zone_folder_busy_wait(setup, monkeypatch, capsys, case):
    error = cl.codeteam_jj.JjError("ccwuji folder busy")
    error.answer = {"verb": "folder", "ok": False, "outcome": "busy", "exit": 4,
                    "lines": ["the lock /repo/.git/wuji/locks/folders.lock is held by pid 4242"]}
    if case == "existing-wait-other":
        error = cl.codeteam_jj.JjError("list failed")
    setup.folder.present = case != "new-wait"
    sleep = Mock(side_effect=lambda *_: setup.events.append("sleep"))
    monkeypatch.setattr(cl, "time", SimpleNamespace(sleep=sleep))
    operation = Mock(side_effect=[error, None])

    def busy_once(*args, **kwargs):
        setup.events.append("busy" if operation.call_count == 0 else "add" if case == "new-wait" else "widen")
        return operation()

    if case == "new-wait":
        setup.add.side_effect = busy_once
    else:
        monkeypatch.setattr(cl.codeteam_jj, "widen_folder", busy_once)
    kwargs = {} if case == "existing-default" else {"wait": True}
    assert cl.ensure_zone_folder(setup.team, "app", sentinel.cfg, **kwargs) == (setup.folder, "zone/app")
    err = capsys.readouterr().err
    if case in ("existing-default", "existing-wait-other"):
        assert len(err.splitlines()) == 1 and "zone folder app not widened" in err
        assert operation.call_count == 1 and sleep.call_count == 0
    elif case == "existing-wait":
        assert setup.events[:9] == ["flock", "zit-enter", "busy", "zit-exit", "exit", "sleep",
                                    "flock", "zit-enter", "widen"]
        assert setup.events[9:11] == ["zit-exit", "exit"]
        assert operation.call_count == 2 and sleep.call_count == 1 and "not widened" not in err
    else:
        assert setup.events == ["flock", "busy", "exit", "sleep", "flock", "add", "exit",
                                "prepare", "exclude", "seed"]
        assert operation.call_count == 2 and sleep.call_count == 1


@pytest.mark.parametrize("command", ["zit", "fold"])
def test_existing_zone_folder_busy_add(setup, monkeypatch, capsys, command):
    error = cl.codeteam_jj.JjError("ccwuji folder busy")
    error.answer = {"verb": "folder", "ok": False, "outcome": "busy", "exit": 4,
                    "lines": ["the lock /repo/.git/wuji/locks/folders.lock is held by pid 4242"]}
    setup.add.side_effect = [error, None]
    sleep = Mock()
    monkeypatch.setattr(cl, "time", SimpleNamespace(sleep=sleep))
    monkeypatch.setattr(cl, "jj_config", Mock(return_value=sentinel.cfg))

    exit_code, folder = None, None
    try:
        folder = cl.existing_zone_folder(setup.team, command, "app")
    except SystemExit as exc:
        exit_code = exc.code
    err = capsys.readouterr().err
    if command == "fold":
        assert exit_code == 1
        assert err == "fold app: ccwuji folder busy\n"
        assert setup.add.call_count == 1
        sleep.assert_not_called()
    else:
        assert exit_code is None
        assert folder is setup.folder
        assert setup.add.call_count == 2
        sleep.assert_called_once()


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q"]))
