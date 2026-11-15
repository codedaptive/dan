"""Squash validates and records finding fixes."""
import contextlib
import importlib.machinery
import importlib.util
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

import pytest

loader = importlib.machinery.SourceFileLoader("cl_squash_fixes", str(Path(__file__).resolve().parents[2] / "bin/codeteam-land"))
spec = importlib.util.spec_from_loader(loader.name, loader)
cl = importlib.util.module_from_spec(spec)
with patch.object(subprocess, "run", return_value=SimpleNamespace(stdout="", returncode=0)):
    loader.exec_module(cl)


@pytest.fixture
def unit(tmp_path, monkeypatch):
    class JjError(Exception):
        pass
    made = SimpleNamespace(change_id="fullchange", commit_id="commit", conflicted=False)
    jj = SimpleNamespace(JjError=JjError, zit_lock=Mock(return_value=contextlib.nullcontext()), squash_out=Mock(return_value=None), squash=Mock(return_value=made), rework=Mock(return_value=made))
    monkeypatch.setattr(cl, "codeteam_jj", jj)
    monkeypatch.setattr(cl, "require_v55", Mock())
    monkeypatch.setattr(cl, "existing_zone_folder", Mock(return_value=tmp_path))
    monkeypatch.setattr(cl, "jj_config", Mock(return_value=tmp_path))
    monkeypatch.setattr(cl, "find_finding", Mock(return_value={"state": "open"}))
    monkeypatch.setattr(cl, "record_fixes", Mock(), raising=False)
    monkeypatch.setattr(subprocess, "run", Mock(side_effect=AssertionError("unexpected subprocess")))
    return SimpleNamespace(team=SimpleNamespace(repo=tmp_path, m={"base": "main"}), jj=jj)


@pytest.mark.parametrize("finding", [None, {"state": "closed"}])
def test_invalid_fix_dies_before_jj(unit, finding):
    cl.find_finding.return_value = finding
    with pytest.raises(SystemExit) as exc:
        cl.cmd_squash(unit.team, SimpleNamespace(zone="app", message=None, fixes=["f#1"]))
    assert exc.value.code == 1
    unit.jj.zit_lock.assert_not_called()
    unit.jj.squash_out.assert_not_called()


@pytest.mark.parametrize("rework", [False, True])
def test_open_fixes_recorded_for_squash_and_rework(unit, rework):
    unit.jj.squash_out.return_value = "old" if rework else None
    cl.cmd_squash(unit.team, SimpleNamespace(zone="app", message=None, fixes=["f#1", "g#2"]))
    cl.record_fixes.assert_called_once_with(unit.team, "fullchange", ["f#1", "g#2"])


def test_namespace_without_fixes_squashes(unit, capsys):
    cl.cmd_squash(unit.team, SimpleNamespace(zone="app", message=None))
    assert capsys.readouterr().out == "squash fullchange commit\n"
    unit.jj.squash.assert_called_once()


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q"]))
