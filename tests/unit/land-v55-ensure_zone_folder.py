"""Unit contracts for zone-folder widening and seeding."""
import fcntl
import importlib.machinery
import importlib.util
import subprocess
import sys
from contextlib import nullcontext
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch, sentinel

import pytest


ROOT = Path(__file__).resolve().parents[2]
loader = importlib.machinery.SourceFileLoader("cl_v55_ensure_zone_folder_unit", str(ROOT / "bin" / "codeteam-land"))
spec = importlib.util.spec_from_loader(loader.name, loader)
cl = importlib.util.module_from_spec(spec)
with patch.object(subprocess, "run", return_value=SimpleNamespace(stdout="", returncode=0)):
    loader.exec_module(cl)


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


@pytest.fixture
def setup(monkeypatch):
    root = FakePath()
    folder = root / "zwt" / "app"
    team = SimpleNamespace(root=root, repo=FakePath(), m={"base": "main"})
    events = []

    class Lock:
        def __enter__(self):
            return self

        def fileno(self):
            return 42

        def __exit__(self, *args):
            events.append("exit")

    seed = Mock(side_effect=lambda *args, **kwargs: events.append("seed"))
    add = Mock(side_effect=lambda *args, **kwargs: events.append("add"))
    flock = Mock(side_effect=lambda *args: events.append("flock"))
    monkeypatch.setitem(cl.ensure_zone_folder.__globals__, "open", Mock(return_value=Lock()))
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
    monkeypatch.setattr(cl, "fcntl", SimpleNamespace(flock=flock, LOCK_EX=fcntl.LOCK_EX))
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


def test_missing_zone_is_seeded_after_lock_exit(setup):
    folder, bookmark = cl.ensure_zone_folder(setup.team, "app", sentinel.cfg)

    assert folder is setup.folder
    assert bookmark == "zone/app"
    setup.seed.assert_called_once_with(setup.team, setup.folder)
    setup.prepare.assert_called_once_with(setup.team, setup.folder)
    assert setup.events == ["flock", "add", "exit", "prepare", "exclude", "seed"]


def test_existing_folder_is_prepared_after_lock_exit_before_seed(setup):
    setup.folder.present = True
    cl.ensure_zone_folder(setup.team, "app", sentinel.cfg)
    setup.prepare.assert_called_once_with(setup.team, setup.folder)
    assert setup.events.index("exit") < setup.events.index("prepare") < setup.events.index("seed")


def test_existing_folder_adds_only_missing_paths_under_both_locks(setup):
    setup.folder.present = True
    cl.zone_folder_paths.return_value = ["app", "temperare.toml"]

    assert cl.ensure_zone_folder(setup.team, "app", sentinel.cfg) == (setup.folder, "zone/app")
    sets = [(args, cwd, config) for args, cwd, config in setup.calls if "sparse" in args and "set" in args]
    assert sets == [(["sparse", "set", "--add", "temperare.toml"], setup.folder, sentinel.cfg)]
    assert (setup.events.index("flock") < setup.events.index("zit-enter") < setup.events.index("set")
            < setup.events.index("zit-exit") < setup.events.index("exit"))
    setup.zit.assert_called_once_with(setup.team.repo, "zone/app", lock=cl.try_exclusive)


def test_existing_folder_with_all_paths_has_no_sparse_set(setup):
    setup.folder.present = True
    cl.zone_folder_paths.return_value = ["app", "temperare.toml"]
    setup.current.append("temperare.toml")
    cl.ensure_zone_folder(setup.team, "app", sentinel.cfg)
    assert any("sparse" in args and "list" in args for args, _, _ in setup.calls)
    assert not any("sparse" in args and "set" in args for args, _, _ in setup.calls)


def test_busy_zit_lock_skips_widen_and_still_seeds(setup, capsys):
    setup.folder.present = True
    setup.zit.side_effect = BlockingIOError()
    assert cl.ensure_zone_folder(setup.team, "app", sentinel.cfg) == (setup.folder, "zone/app")
    assert setup.calls == []
    setup.seed.assert_called_once_with(setup.team, setup.folder)
    setup.zit.assert_called_once_with(setup.team.repo, "zone/app", lock=cl.try_exclusive)
    assert capsys.readouterr().err == ""


def test_jj_error_is_reported_and_folder_still_seeded(setup, monkeypatch, capsys):
    setup.folder.present = True
    def jj(args, cwd, config, run):
        if "sparse" in args and "list" in args:
            raise cl.codeteam_jj.JjError("list failed")
        return SimpleNamespace(stdout="jj 0.47.1\n")
    monkeypatch.setattr(cl.codeteam_jj, "_jj", jj)
    assert cl.ensure_zone_folder(setup.team, "app", sentinel.cfg) == (setup.folder, "zone/app")
    assert capsys.readouterr().err.splitlines() == ["zone folder app not widened: list failed"]
    setup.seed.assert_called_once_with(setup.team, setup.folder)


def test_path_error_is_reported_and_folder_still_seeded(setup, capsys):
    setup.folder.present = True
    cl.zone_folder_paths.side_effect = SystemExit(2)
    assert cl.ensure_zone_folder(setup.team, "app", sentinel.cfg) == (setup.folder, "zone/app")
    lines = capsys.readouterr().err.splitlines()
    assert len(lines) == 1 and lines[0].startswith("zone folder app not widened")
    setup.seed.assert_called_once_with(setup.team, setup.folder)


def test_new_folder_does_not_try_zit_or_widen(setup):
    assert cl.ensure_zone_folder(setup.team, "app", sentinel.cfg) == (setup.folder, "zone/app")
    setup.add.assert_called_once()
    setup.zit.assert_not_called()
    assert setup.calls == []


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q"]))
