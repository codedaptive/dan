"""The per-folder prepare command and its digest mark."""
import fcntl
import importlib.machinery
import importlib.util
import subprocess
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

import pytest

ROOT = Path(__file__).resolve().parents[2]
loader = importlib.machinery.SourceFileLoader("cl_prepare_unit", str(ROOT / "bin" / "codeteam-land"))
spec = importlib.util.spec_from_loader(loader.name, loader)
cl = importlib.util.module_from_spec(spec)
with patch.object(subprocess, "run", return_value=SimpleNamespace(stdout="", returncode=0)):
    loader.exec_module(cl)


@pytest.fixture
def setup(monkeypatch):
    files = {}
    dirs = set()
    events = []
    held = [False]

    class FakePath:
        def __init__(self, path):
            self.path = str(path)

        def __str__(self):
            return self.path

        def __truediv__(self, name):
            return FakePath(self.path + "/" + name)

        def exists(self):
            if self.path.endswith("/codeteam-prepared"):
                events.append(("check", held[0]))
            return self.path in files or self.path in dirs

        def is_dir(self):
            return self.path in dirs

        def read_bytes(self):
            return files[self.path]

        def read_text(self):
            return files[self.path]

        def write_text(self, text):
            events.append(("write", held[0]))
            files[self.path] = text

    class Lock:
        def __enter__(self):
            return self

        def fileno(self):
            return 42

        def __exit__(self, *args):
            events.append("unlock")
            held[0] = False

    def flock(fd, operation):
        assert (fd, operation) == (42, fcntl.LOCK_EX)
        held[0] = True
        events.append("lock")

    errors = []

    def die(message, code):
        errors.append(message)
        raise SystemExit(code)

    tree = FakePath("tree")
    gitdir = FakePath("gitdir")
    cfg = {"prepare": "install", "prepare_key": "lock"}
    team = SimpleNamespace(c=lambda key, default: cfg.get(key, default))
    run = Mock(side_effect=lambda *args, **kwargs: (events.append(("run", held[0])) or
               SimpleNamespace(returncode=0, stdout="", stderr="")))
    out = Mock(return_value=str(gitdir))
    lock_open = Mock(side_effect=lambda *args: Lock())
    monkeypatch.setattr(cl, "Path", FakePath)
    monkeypatch.setitem(cl.prepare.__globals__, "open", lock_open)
    monkeypatch.setattr(cl, "fcntl", SimpleNamespace(flock=flock, LOCK_EX=fcntl.LOCK_EX))
    monkeypatch.setattr(cl, "subprocess", SimpleNamespace(run=run))
    monkeypatch.setattr(cl, "out", out)
    monkeypatch.setattr(cl, "team_env", Mock(return_value={"TEST": "1"}))
    monkeypatch.setattr(cl, "die", die)
    return SimpleNamespace(tree=tree, gitdir=gitdir, cfg=cfg, team=team, run=run, out=out,
                           files=files, dirs=dirs, events=events, lock_open=lock_open, errors=errors)


def test_no_prepare_does_not_touch_tree(setup, monkeypatch):
    setup.cfg["prepare"] = ""
    monkeypatch.setattr(cl, "Path", Mock(side_effect=AssertionError("path touched")))
    cl.prepare(setup.team, setup.tree)
    setup.out.assert_not_called()
    setup.run.assert_not_called()
    setup.lock_open.assert_not_called()


def test_jj_mark_and_command_without_git(setup):
    setup.dirs.add("tree/.jj")
    setup.files["tree/lock"] = b"abc"
    cl.prepare(setup.team, setup.tree)
    assert setup.files["tree/.jj/codeteam-prepared"] == "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad\n"
    setup.out.assert_not_called()
    setup.run.assert_called_once_with("install", shell=True, cwd=setup.tree, capture_output=True, text=True, env={"TEST": "1"})


def test_git_mark_uses_absolute_git_dir(setup):
    cl.prepare(setup.team, setup.tree)
    setup.out.assert_called_once_with(setup.tree, "rev-parse", "--path-format=absolute", "--git-dir")
    assert setup.files["gitdir/codeteam-prepared"] == "none\n"


def test_same_digest_skips_command(setup):
    setup.files["gitdir/codeteam-prepared"] = "none\n"
    cl.prepare(setup.team, setup.tree)
    setup.run.assert_not_called()
    assert setup.files["gitdir/codeteam-prepared"] == "none\n"


def test_changed_digest_reruns_and_replaces_mark(setup):
    setup.files["gitdir/codeteam-prepared"] = "none\n"
    setup.files["tree/lock"] = b"abc"
    cl.prepare(setup.team, setup.tree)
    setup.run.assert_called_once()
    assert setup.files["gitdir/codeteam-prepared"] == "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad\n"


def test_absent_default_key_marks_none(setup):
    del setup.cfg["prepare_key"]
    cl.prepare(setup.team, setup.tree)
    assert setup.files["gitdir/codeteam-prepared"] == "none\n"


def test_failure_reports_tail_and_does_not_write_mark(setup):
    setup.run.side_effect = None
    setup.run.return_value = SimpleNamespace(returncode=7, stdout="x" * 510, stderr="TAIL  ")
    with pytest.raises(SystemExit) as exc:
        cl.prepare(setup.team, setup.tree)
    assert exc.value.code == 1
    assert setup.errors == ["prepare failed in tree: " + "x" * 496 + "TAIL"]
    assert "gitdir/codeteam-prepared" not in setup.files


def test_exclusive_lock_covers_mark_check_run_and_write(setup):
    cl.prepare(setup.team, setup.tree)
    assert setup.events == ["lock", ("check", True), ("run", True), ("write", True), "unlock"]
    args, kwargs = setup.lock_open.call_args
    assert str(args[0]) == "gitdir/codeteam-prepare.lock"
    assert args[1:] == ("a",)
    assert kwargs == {}


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-q"]))
