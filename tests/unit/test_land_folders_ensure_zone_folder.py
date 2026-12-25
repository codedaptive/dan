# codechi:test zit
"""Unit contracts for zone-folder widening and seeding."""
from contextlib import contextmanager
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from dan.landing.folders import zones
from dan.model.errors import JjError
from dan.testing.landing_folders import folder_case
from dan.testing.landing_jobs import isolate


@pytest.fixture
def setup(monkeypatch, tmp_path):
    root = Path("/team")
    folder = root / "zwt/app"
    ports = folder_case(root, tmp_path, ensure_zone_branch=lambda team, zone: "zone/" + zone,
                        root_links=Mock(), build_dirs=Mock(), try_exclusive=Mock())
    team = SimpleNamespace(root=root, repo=root / "repo", dir=tmp_path, m={"base": "main"})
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
    ports.history.exclusive = exclusive
    prepare = Mock(side_effect=lambda *args: events.append("prepare"))
    ports.prepare = prepare
    ports.seed_folder = seed
    ports.git = Mock(return_value=SimpleNamespace(returncode=0))
    monkeypatch.setattr(zones, "zone_folder_paths", Mock(return_value=["app"]))
    calls = []

    def widen(folder, paths, **kwargs):
        calls.append((folder, list(paths)))
        events.append("set")
        return ()

    class ZitLock:
        def __enter__(self):
            events.append("zit-enter")

        def __exit__(self, *args):
            events.append("zit-exit")

    zit = Mock(side_effect=lambda *args, **kwargs: ZitLock())
    ports.history.widen_folder = widen
    ports.history.zit_lock = zit
    ports.history.add_zone_folder = add
    ports.exclude = Mock(side_effect=lambda *args: events.append("exclude"))
    return SimpleNamespace(ports=ports, team=team, folder=folder, seed=seed, add=add, prepare=prepare, events=events,
                           calls=calls, zit=zit)


def test_existing_zone_is_seeded_and_returns_folder_and_bookmark(setup):
    setup.ports.files.ensure_folder(setup.folder)

    folder, bookmark = zones.ensure_zone_folder(setup.ports, setup.team, "app")

    assert folder == setup.folder
    assert bookmark == "zone/app"
    setup.seed.assert_called_once_with(setup.team, setup.folder, wait=False)
    setup.add.assert_not_called()
    setup.prepare.assert_called_once_with(setup.team, setup.folder)
    assert setup.events.index("exit") < setup.events.index("prepare") < setup.events.index("seed")


def test_missing_zone_is_seeded_after_lock_exit(setup):
    folder, bookmark = zones.ensure_zone_folder(setup.ports, setup.team, "app")

    assert folder == setup.folder
    assert bookmark == "zone/app"
    setup.seed.assert_called_once_with(setup.team, setup.folder, wait=False)
    setup.prepare.assert_called_once_with(setup.team, setup.folder)
    assert setup.events == ["flock", "add", "exit", "prepare", "exclude", "seed"]
    setup.add.assert_called_once()
    setup.zit.assert_not_called()
    assert setup.calls == []


@pytest.mark.parametrize("existing", [True, False], ids=["existing", "new"])
def test_zone_paths_are_resolved_outside_locks_and_applied(setup, monkeypatch, existing):
    if existing:
        setup.ports.files.ensure_folder(setup.folder)
    landing_lock = Mock(wraps=setup.ports.files.lock)
    monkeypatch.setattr(setup.ports.files, "lock", landing_lock)
    zones.zone_folder_paths.side_effect = lambda *args: (setup.events.append("paths") or
                                                      ["app", "tao.toml", "tests/unit/conftest.py"])

    assert zones.ensure_zone_folder(setup.ports, setup.team, "app") == (setup.folder, "zone/app")
    zones.zone_folder_paths.assert_called_once_with(setup.ports, setup.team, "app")
    if existing:
        landing_lock.assert_called_once_with(setup.team.dir / "v55-change-app.lock", mode=0o666, timeout=0)
        assert setup.calls == [(setup.folder, ["app", "tao.toml", "tests/unit/conftest.py"])]
        assert (setup.events.index("flock") < setup.events.index("zit-enter") < setup.events.index("set")
                < setup.events.index("zit-exit") < setup.events.index("exit"))
        setup.zit.assert_called_once_with(setup.team.repo, "zone/app", lock=setup.ports.try_exclusive)
    else:
        landing_lock.assert_not_called()
        assert setup.add.call_count == 1
        assert setup.add.call_args.args[:5] == (setup.team.repo, setup.folder, "zwt-app", "zone/app",
                                               ["app", "tao.toml", "tests/unit/conftest.py"])
    paths = setup.events.index("paths")
    assert paths < setup.events.index("flock") or paths > setup.events.index("exit")
    if existing:
        assert paths < setup.events.index("zit-enter") or paths > setup.events.index("zit-exit")


def test_busy_zit_lock_skips_widen_and_still_seeds(setup, capsys):
    setup.ports.files.ensure_folder(setup.folder)
    setup.zit.side_effect = BlockingIOError()
    assert zones.ensure_zone_folder(setup.ports, setup.team, "app") == (setup.folder, "zone/app")
    assert setup.calls == []
    setup.seed.assert_called_once_with(setup.team, setup.folder, wait=False)
    setup.zit.assert_called_once_with(setup.team.repo, "zone/app", lock=setup.ports.try_exclusive)
    assert capsys.readouterr().err == ""


@pytest.mark.parametrize("failure, reason", [("jj", ": list failed"), ("paths", ""), ("walk-jj", ": file list failed")],
                         ids=["jj-error", "path-error", "walk-jj-error"])
def test_widen_error_is_reported_and_folder_still_seeded(setup, monkeypatch, capsys, failure, reason):
    setup.ports.files.ensure_folder(setup.folder)
    if failure == "jj":
        setup.ports.history.widen_folder = Mock(side_effect=JjError("list failed"))
    elif failure == "walk-jj":
        zones.zone_folder_paths.side_effect = JjError("file list failed")
    else:
        zones.zone_folder_paths.side_effect = SystemExit(2)
    assert zones.ensure_zone_folder(setup.ports, setup.team, "app") == (setup.folder, "zone/app")
    lines = capsys.readouterr().err.splitlines()
    assert len(lines) == 1 and lines[0].startswith("zone folder app not widened" + reason)
    setup.seed.assert_called_once_with(setup.team, setup.folder, wait=False)


@pytest.mark.parametrize("case", ["existing-wait", "new-wait", "existing-default", "existing-wait-other"])
def test_zone_folder_busy_wait(setup, monkeypatch, capsys, case):
    error = JjError("ccwuji folder busy")
    error.answer = {"verb": "folder", "ok": False, "outcome": "busy", "exit": 4,
                    "lines": ["the lock /repo/.git/wuji/locks/folders.lock is held by pid 4242"]}
    if case == "existing-wait-other":
        error = JjError("list failed")
    if case != "new-wait":
        setup.ports.files.ensure_folder(setup.folder)
    sleep = Mock(side_effect=lambda *_: setup.events.append("sleep"))
    monkeypatch.setattr(setup.ports.clock, "sleep", sleep)
    operation = Mock(side_effect=[error, None])

    def busy_once(*args, **kwargs):
        setup.events.append("busy" if operation.call_count == 0 else "add" if case == "new-wait" else "widen")
        return operation()

    if case == "new-wait":
        setup.add.side_effect = busy_once
    else:
        setup.ports.history.widen_folder = busy_once
    kwargs = {} if case == "existing-default" else {"wait": True}
    assert zones.ensure_zone_folder(setup.ports, setup.team, "app", **kwargs) == (setup.folder, "zone/app")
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


@pytest.mark.parametrize("command", ["zit", "squash"])
def test_existing_zone_folder_busy_add(setup, monkeypatch, capsys, command):
    error = JjError("ccwuji folder busy")
    error.answer = {"verb": "folder", "ok": False, "outcome": "busy", "exit": 4,
                    "lines": ["the lock /repo/.git/wuji/locks/folders.lock is held by pid 4242"]}
    setup.add.side_effect = [error, None]
    sleep = Mock()
    monkeypatch.setattr(setup.ports.clock, "sleep", sleep)

    exit_code, folder = None, None
    try:
        folder = zones.existing_zone_folder(setup.ports, setup.team, command, "app")
    except SystemExit as exc:
        exit_code = exc.code
    capsys.readouterr()
    assert exit_code is None
    assert folder == setup.folder
    assert setup.add.call_count == 2
    sleep.assert_called_once()


@pytest.fixture(autouse=True)
def isolate_jobs(monkeypatch):
    isolate(monkeypatch, zones, 'git', 'prepare', 'root_links', 'seed_folder')
