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
def setup(tmp_path, monkeypatch):
    tree = tmp_path / "tree"
    tree.mkdir()
    gitdir = tmp_path / "gitdir"
    gitdir.mkdir()
    cfg = {"prepare": "install", "prepare_key": "lock"}
    team = SimpleNamespace(c=lambda key, default: cfg.get(key, default))
    run = Mock(return_value=SimpleNamespace(returncode=0, stdout="", stderr=""))
    out = Mock(return_value=str(gitdir))
    monkeypatch.setattr(cl, "subprocess", SimpleNamespace(run=run))
    monkeypatch.setattr(cl, "out", out)
    monkeypatch.setattr(cl, "team_env", Mock(return_value={"TEST": "1"}))
    return SimpleNamespace(tree=tree, gitdir=gitdir, cfg=cfg, team=team, run=run, out=out)


def test_no_prepare_does_not_touch_tree(setup, monkeypatch):
    setup.cfg["prepare"] = ""
    monkeypatch.setattr(cl, "Path", Mock(side_effect=AssertionError("path touched")))
    cl.prepare(setup.team, setup.tree)
    setup.out.assert_not_called()
    setup.run.assert_not_called()


def test_jj_mark_and_command_without_git(setup):
    (setup.tree / ".jj").mkdir()
    (setup.tree / "lock").write_text("abc")
    cl.prepare(setup.team, setup.tree)
    assert (setup.tree / ".jj" / "codeteam-prepared").is_file()
    assert (setup.tree / ".jj" / "codeteam-prepared").read_text() == "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad\n"
    setup.out.assert_not_called()
    setup.run.assert_called_once_with("install", shell=True, cwd=setup.tree, capture_output=True, text=True, env={"TEST": "1"})


def test_git_mark_uses_absolute_git_dir(setup):
    cl.prepare(setup.team, setup.tree)
    setup.out.assert_called_once_with(setup.tree, "rev-parse", "--path-format=absolute", "--git-dir")
    assert (setup.gitdir / "codeteam-prepared").read_text() == "none\n"


def test_same_digest_skips_command(setup):
    (setup.gitdir / "codeteam-prepared").write_text("none\n")
    cl.prepare(setup.team, setup.tree)
    setup.run.assert_not_called()


def test_changed_digest_reruns_and_replaces_mark(setup):
    (setup.gitdir / "codeteam-prepared").write_text("none\n")
    (setup.tree / "lock").write_text("abc")
    cl.prepare(setup.team, setup.tree)
    setup.run.assert_called_once()
    assert (setup.gitdir / "codeteam-prepared").read_text() == "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad\n"


def test_absent_default_key_marks_none(setup):
    del setup.cfg["prepare_key"]
    cl.prepare(setup.team, setup.tree)
    assert (setup.gitdir / "codeteam-prepared").read_text() == "none\n"


def test_failure_reports_tail_and_does_not_write_mark(setup, capsys):
    setup.run.return_value = SimpleNamespace(returncode=7, stdout="x" * 510, stderr="TAIL  ")
    with pytest.raises(SystemExit) as exc:
        cl.prepare(setup.team, setup.tree)
    assert exc.value.code == 1
    assert f"prepare failed in {setup.tree}: " + "x" * 496 + "TAIL" in capsys.readouterr().err
    assert not (setup.gitdir / "codeteam-prepared").exists()


def test_exclusive_lock_covers_mark_check_run_and_write(setup, monkeypatch):
    mark = setup.gitdir / "codeteam-prepared"
    seen = []
    real_exists, real_write = Path.exists, Path.write_text
    held = [False]

    def flock(fd, operation):
        if operation == fcntl.LOCK_EX:
            held[0] = True
            seen.append("lock")

    def exists(path):
        if path == mark:
            seen.append(("check", held[0]))
        return real_exists(path)

    def write(path, data, *args, **kwargs):
        if path == mark:
            seen.append(("write", held[0]))
        return real_write(path, data, *args, **kwargs)

    setup.run.side_effect = lambda *args, **kwargs: (seen.append(("run", held[0])) or SimpleNamespace(returncode=0, stdout="", stderr=""))
    monkeypatch.setattr(cl, "fcntl", SimpleNamespace(flock=flock, LOCK_EX=fcntl.LOCK_EX))
    monkeypatch.setattr(Path, "exists", exists)
    monkeypatch.setattr(Path, "write_text", write)
    cl.prepare(setup.team, setup.tree)
    assert seen == ["lock", ("check", True), ("run", True), ("write", True)]
    assert (setup.gitdir / "codeteam-prepare.lock").exists()


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-q"]))
