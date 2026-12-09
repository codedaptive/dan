"""Unit contracts for squash and rework: what they print, and a refused one."""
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

    @contextmanager
    def zit_lock(repo, key):
        yield

    fake = SimpleNamespace(JjError=JjError, zit_lock=zit_lock, squash_out=Mock(return_value=None), squash=Mock(),
                           rework=Mock(), _git=Mock(return_value=SimpleNamespace(stdout="")))
    monkeypatch.setattr(cl, "codeteam_jj", fake)
    monkeypatch.setattr(cl, "require_v55", Mock())
    monkeypatch.setattr(cl, "existing_zone_folder", Mock(return_value=tmp_path / "app"))
    monkeypatch.setattr(cl, "jj_config", Mock(return_value=object()))
    monkeypatch.setattr(cl, "zone_set", Mock(return_value=None))  # the zone is in no landing set
    monkeypatch.setattr(cl, "widen_zone_folder", Mock())  # the widen after a squash is not under test here
    monkeypatch.setattr(subprocess, "run", Mock(side_effect=AssertionError("unexpected subprocess")))
    return SimpleNamespace(fake=fake, team=SimpleNamespace(repo=tmp_path / "repo", dir=tmp_path, m={"base": "main"}),
                           args=SimpleNamespace(zone="app", message=None))


@pytest.mark.parametrize("path", ["squash", "rework"])
def test_plain_jj_error(unit, capsys, path):
    unit.fake.squash_out.return_value = "existing-change" if path == "rework" else None
    getattr(unit.fake, path).side_effect = unit.fake.JjError("boom")
    with pytest.raises(SystemExit) as exc:
        cl.cmd_squash(unit.team, unit.args)
    assert exc.value.code == 1
    out = capsys.readouterr()
    assert out.out == ""
    assert out.err == "squash app: boom\n"


def test_clean_squash_without_folders_open_type(unit, capsys):
    unit.fake.squash.return_value = SimpleNamespace(change_id="c", commit_id="k", conflicted=False)
    cl.cmd_squash(unit.team, unit.args)
    out = capsys.readouterr()
    assert out.out == "squash c k\n"
    assert out.err == ""


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q"]))
