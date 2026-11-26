"""Unit contracts for squash and rework when work folders are open."""
import importlib
import subprocess
import sys
from contextlib import contextmanager
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

setup = importlib.import_module("land-v55-setup")

cl = setup.load_entry("cl_v55_squash_open_folders")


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
                           squash_out=Mock(return_value=None), squash=Mock(), rework=Mock(),
                           _FOLDER_NAMES=object(), folder_names="", history=Mock(return_value="jj"))

    def log(folder, revset, template, cfg, limit):
        if revset == "roots(main..zone/app):: & working_copies() ~ @" and template is fake._FOLDER_NAMES:
            return fake.folder_names
        return ""

    fake._log = log
    monkeypatch.setattr(cl, "codeteam_jj", fake)
    monkeypatch.setattr(cl, "require_v55", Mock())
    monkeypatch.setattr(cl, "existing_zone_folder", Mock(return_value=tmp_path / "app"))
    monkeypatch.setattr(cl, "jj_config", Mock(return_value=object()))
    monkeypatch.setattr(cl, "zone_set", Mock(return_value=None))  # the zone is in no landing set
    monkeypatch.setattr(cl, "widen_zone_folder", Mock())  # the widen after a squash is not under test here
    monkeypatch.setattr(subprocess, "run", Mock(side_effect=AssertionError("unexpected subprocess")))
    return SimpleNamespace(fake=fake, events=events,
                           team=SimpleNamespace(repo=tmp_path / "repo", dir=tmp_path, m={"base": "main"}),
                           args=SimpleNamespace(zone="app", message=None))


@pytest.mark.parametrize("folder_names, stderr", [
    # A request folder and a partner zone's folder left on a G4 merge: both are named, though only the first joins.
    pytest.param("rwt-WO-1\nzwt-api\n",
                 "squash app: left in place, folders on the zone's work: rwt-WO-1, zwt-api\n", id="open"),
    pytest.param("", "", id="none"),
])
def test_first_squash_leaves_open_folders_for_join(unit, capsys, folder_names, stderr):
    unit.fake.folder_names = folder_names
    unit.fake.squash.return_value = SimpleNamespace(change_id="c", commit_id="k", conflicted=False)
    assert cl.cmd_squash(unit.team, unit.args) is None
    out = capsys.readouterr()
    assert out.out == "squash c k\n"
    assert out.err == stderr


def test_open_folders_waits_and_releases_lock(unit, capsys, monkeypatch):
    stderr = ("squash app waits: folders open on its squash out: rwt-WO-1, rwt-WO-2; join them first: "
              "a fold into a squash out waits until they have joined and zit has passed\n")
    unit.fake.squash_out.return_value = "existing-change"
    unit.fake.rework.side_effect = unit.fake.FoldersOpen(("rwt-WO-1", "rwt-WO-2"))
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
    unit.fake.rework.assert_called_once()


@pytest.mark.parametrize("path, has_folders_type", [
    pytest.param("squash", True, id="squash-with-type"),
    pytest.param("rework", True, id="rework-with-type"),
    pytest.param("squash", False, id="squash-without-type"),
])
def test_plain_jj_error(unit, capsys, path, has_folders_type):
    if not has_folders_type:
        del unit.fake.FoldersOpen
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


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q"]))
