"""Unit contracts for squash refusals when work folders are open."""
import importlib.machinery
import importlib.util
import subprocess
import sys
from contextlib import contextmanager
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

import pytest

ROOT = Path(__file__).resolve().parents[2]
loader = importlib.machinery.SourceFileLoader("cl_v55_squash_open_folders", str(ROOT / "bin" / "codeteam-land"))
spec = importlib.util.spec_from_loader(loader.name, loader)
cl = importlib.util.module_from_spec(spec)
with patch.object(subprocess, "run", return_value=SimpleNamespace(stdout="", returncode=0)):
    loader.exec_module(cl)


@pytest.fixture
def unit(tmp_path, monkeypatch):
    class JjError(Exception):
        pass

    class FoldersOpen(JjError):
        def __init__(self, folders):
            self.folders = tuple(folders)
            super().__init__("open: " + ", ".join(self.folders))

    events = []

    @contextmanager
    def zit_lock(repo, key):
        events.append("lock entered")
        try:
            yield
        finally:
            events.append("lock exited")

    fake = SimpleNamespace(JjError=JjError, FoldersOpen=FoldersOpen, zit_lock=zit_lock,
                           squash_out=Mock(return_value=None), squash=Mock(), rework=Mock())
    monkeypatch.setattr(cl, "codeteam_jj", fake)
    monkeypatch.setattr(cl, "require_v55", Mock())
    monkeypatch.setattr(cl, "existing_zone_folder", Mock(return_value=tmp_path / "app"))
    monkeypatch.setattr(cl, "jj_config", Mock(return_value=object()))
    monkeypatch.setattr(subprocess, "run", Mock(side_effect=AssertionError("unexpected subprocess")))
    return SimpleNamespace(fake=fake, events=events,
                           team=SimpleNamespace(repo=tmp_path / "repo", m={"base": "main"}),
                           args=SimpleNamespace(zone="app", message=None))


@pytest.mark.parametrize(
    ("path", "folders", "stderr"),
    [
        ("squash", ("rwt-WO-1", "rwt-WO-2"),
         "squash app waits: folders open on its work: rwt-WO-1, rwt-WO-2; join them first: "
         "the squash waits until they have joined and zit has passed\n"),
        ("rework", ("rwt-WO-1", "rwt-WO-2"),
         "squash app waits: folders open on its work: rwt-WO-1, rwt-WO-2; join them first: "
         "the squash waits until they have joined and zit has passed\n"),
        ("squash", ("rwt-WO-9",),
         "squash app waits: folders open on its work: rwt-WO-9; join them first: "
         "the squash waits until they have joined and zit has passed\n"),
    ],
    ids=["squash-two-folders", "rework-two-folders", "squash-one-folder"],
)
def test_open_folders_waits_and_releases_lock(unit, capsys, monkeypatch, path, folders, stderr):
    unit.fake.squash_out.return_value = "existing-change" if path == "rework" else None
    getattr(unit.fake, path).side_effect = unit.fake.FoldersOpen(folders)
    die = cl.die

    def record_die(message, code):
        unit.events.append(("die", message, code))
        die(message, code)

    monkeypatch.setattr(cl, "die", record_die)
    with pytest.raises(SystemExit) as exc:
        cl.cmd_squash(unit.team, unit.args)
    assert exc.value.code == 3
    out = capsys.readouterr()
    assert out.out == ""
    assert out.err == stderr
    assert unit.events == ["lock entered", "lock exited", ("die", stderr.removesuffix("\n"), 3)]
    getattr(unit.fake, path).assert_called_once()


@pytest.mark.parametrize("path", ["squash", "rework"])
def test_plain_jj_error_with_folders_open_type(unit, capsys, path):
    unit.fake.squash_out.return_value = "existing-change" if path == "rework" else None
    getattr(unit.fake, path).side_effect = unit.fake.JjError("boom")
    with pytest.raises(SystemExit) as exc:
        cl.cmd_squash(unit.team, unit.args)
    assert exc.value.code == 1
    out = capsys.readouterr()
    assert out.out == ""
    assert out.err == "squash app: boom\n"


def test_clean_squash_without_folders_open_type(unit, capsys):
    del unit.fake.FoldersOpen
    unit.fake.squash.return_value = SimpleNamespace(change_id="c", commit_id="k", conflicted=False)
    cl.cmd_squash(unit.team, unit.args)
    out = capsys.readouterr()
    assert out.out == "squash c k\n"
    assert out.err == ""


def test_plain_jj_error_without_folders_open_type(unit, capsys):
    del unit.fake.FoldersOpen
    unit.fake.squash.side_effect = unit.fake.JjError("boom")
    with pytest.raises(SystemExit) as exc:
        cl.cmd_squash(unit.team, unit.args)
    assert exc.value.code == 1
    out = capsys.readouterr()
    assert out.out == ""
    assert out.err == "squash app: boom\n"


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q"]))
