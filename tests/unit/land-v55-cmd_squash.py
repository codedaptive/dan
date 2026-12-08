"""Squash validates and records finding fixes."""
import contextlib
import importlib
import subprocess
import sys
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

setup = importlib.import_module("land-v55-setup")

cl = setup.load_entry("cl_squash_fixes")


@pytest.fixture
def unit(tmp_path, monkeypatch):
    class JjError(Exception):
        pass
    made = SimpleNamespace(change_id="fullchange", commit_id="commit", conflicted=False)
    jj = SimpleNamespace(JjError=JjError, zit_lock=Mock(return_value=contextlib.nullcontext()), squash_out=Mock(return_value=None), squash=Mock(return_value=made), rework=Mock(return_value=made), _log=Mock(return_value=""),
                         _conflict_lines=Mock(return_value=[]), file_list=Mock(return_value=[]),
                         _FOLDER_NAMES=object(), history=Mock(return_value="jj"))
    monkeypatch.setattr(cl, "codeteam_jj", jj)
    monkeypatch.setattr(cl, "require_v55", Mock())
    folder, cfg = tmp_path / "zwt" / "app", tmp_path / "jj.toml"
    monkeypatch.setattr(cl, "existing_zone_folder", Mock(return_value=folder))
    monkeypatch.setattr(cl, "jj_config", Mock(return_value=cfg))
    monkeypatch.setattr(cl, "find_finding", Mock(return_value={"state": "open"}))
    monkeypatch.setattr(cl, "record_fixes", Mock(), raising=False)
    monkeypatch.setattr(cl, "zone_set", Mock(return_value=None))  # the zone is in no landing set
    monkeypatch.setattr(cl, "widen_zone_folder", Mock())
    monkeypatch.setattr(subprocess, "run", Mock(side_effect=AssertionError("unexpected subprocess")))
    return SimpleNamespace(team=SimpleNamespace(repo=tmp_path, m={"base": "main"}), jj=jj, folder=folder, cfg=cfg)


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
    cl.record_fixes.assert_called_once_with(unit.team, "fullchange", ["f#1", "g#2"], "app")
    cl.widen_zone_folder.assert_called_once_with(unit.team, "app", unit.folder, unit.cfg, held=True)


@pytest.mark.parametrize("case", ["conflicted-tip", "older-conflict-clean-tip", "marker-path-only",
                                  "message-and-fixes", "rework"])
def test_refuses_before_squash(unit, monkeypatch, capsys, case):
    older = case == "older-conflict-clean-tip"
    marker = case == "marker-path-only"
    commit = "oldcommit" if older else "tipcommit"
    path = "app/.jjconflict-base-0/a.txt" if marker else "app/a.txt"
    def log(folder, revset, template, cfg, run):
        if "conflicts()" in revset:
            if marker:
                return ""
            if case == "conflicted-tip":
                return "tipcommit\noldcommit"
            return commit
        return "tipcommit " + ("clean" if older or marker else "conflicted") if revset == "zone/app" else ""

    unit.jj._log.side_effect = log
    unit.jj._conflict_lines.side_effect = lambda folder, rev, cfg, run: [
        ("app/old.txt" if case == "conflicted-tip" and rev == "oldcommit" else path, "conflict")]

    unit.jj.file_list.return_value = [path] if marker else []
    unit.jj.squash_out.return_value = "old" if case == "rework" else None
    rework = Mock(return_value=(SimpleNamespace(change_id="made", commit_id="made", conflicted=False), (), ()))
    partner = Mock()
    monkeypatch.setattr(cl, "rework_moving_folders", rework)
    monkeypatch.setattr(cl, "partner_folders_home", partner)
    with pytest.raises(SystemExit) as exc:
        cl.cmd_squash(unit.team, SimpleNamespace(zone="app", message="m" if case == "message-and-fixes" else None,
                                                fixes=["f#1"] if case == "message-and-fixes" else []))
    assert exc.value.code == 2
    for call in (unit.jj.squash, unit.jj.rework, rework, partner, cl.record_fixes, cl.widen_zone_folder):
        call.assert_not_called()
    err = capsys.readouterr().err
    assert path in err
    if not marker:
        assert commit in err
    if case == "conflicted-tip":
        assert "app/old.txt" in err
        assert err.index("oldcommit") < err.index("tipcommit")
    if older:
        assert "fold oldcommit::tipcommit- into it with codeteam-land " in err
        assert err.rstrip().endswith(" fold app")
    assert "jj squash" not in err


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q"]))
