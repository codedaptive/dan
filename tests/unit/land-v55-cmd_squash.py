"""Squash validates and records finding fixes."""
import contextlib
import importlib
import json
import subprocess
import sys
from types import SimpleNamespace
from unittest.mock import Mock, call

import pytest

setup = importlib.import_module("land-v55-setup")

cl = setup.load_entry("cl_squash_fixes")


@pytest.fixture
def unit(tmp_path, monkeypatch):
    class JjError(Exception):
        pass
    made = SimpleNamespace(change_id="fullchange", commit_id="commit", conflicted=False)
    jj = SimpleNamespace(JjError=JjError, zit_lock=Mock(return_value=contextlib.nullcontext()), squash_out=Mock(return_value=None), squash=Mock(return_value=made), rework=Mock(return_value=made),
                         _git=Mock(return_value=SimpleNamespace(stdout="")),
                         codeteam_ccwuji=Mock(return_value={"outcome": "paused", "paused": {"commit": "e95b43d1", "onto": "3a90a7ff", "files": ["shared.txt"]}}))
    monkeypatch.setattr(cl, "codeteam_jj", jj)
    monkeypatch.setattr(cl, "require_v55", Mock())
    folder = tmp_path / "zwt" / "app"
    monkeypatch.setattr(cl, "existing_zone_folder", Mock(return_value=folder))
    monkeypatch.setattr(cl, "find_finding", Mock(return_value={"state": "open"}))
    monkeypatch.setattr(cl, "record_fixes", Mock(), raising=False)
    monkeypatch.setattr(cl, "widen_zone_folder", Mock())
    monkeypatch.setattr(cl, "approved_commit", Mock(return_value=None))
    monkeypatch.setattr(subprocess, "run", Mock(side_effect=AssertionError("unexpected subprocess")))
    return SimpleNamespace(team=SimpleNamespace(repo=tmp_path, m={"base": "main"}), jj=jj, folder=folder)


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
    lock_state = {"held": False}
    held_at_widen = []

    @contextlib.contextmanager
    def zit_lock(*args):
        lock_state["held"] = True
        try:
            yield
        finally:
            lock_state["held"] = False

    unit.jj.zit_lock.side_effect = zit_lock
    cl.widen_zone_folder.side_effect = lambda *args, **kwargs: held_at_widen.append(lock_state["held"])
    unit.jj.squash_out.return_value = "old" if rework else None
    cl.cmd_squash(unit.team, SimpleNamespace(zone="app", message=None, fixes=["f#1", "g#2"]))
    cl.record_fixes.assert_called_once_with(unit.team, "fullchange", ["f#1", "g#2"], "app")
    assert (cl.widen_zone_folder.call_args_list, held_at_widen) == (
        [call(unit.team, "app", unit.folder, wait=True)], [False])


CONFLICT = {"outcome": "conflict", "files": ["src/one.py", "src/two.py"]}
PAUSED = {"verb": "squash", "ok": False, "outcome": "zone-paused", "exit": 3,
          "lines": ["zone b is paused in /x/zwt/b: after-publish left its replay onto origin conflicted",
                    "nothing was squashed and no ref moved"],
          "owner": "the zone's coordinator", "paused_folder": "/x/zwt/b"}


@pytest.mark.parametrize("method,answer,code,out", [
    ("squash", CONFLICT, 2, "squash app: conflicted\n  src/one.py\n  src/two.py\n"),
    ("rework", CONFLICT, 2, "squash app: conflicted\n  src/one.py\n  src/two.py\n"),
    ("squash", {"outcome": "refused"}, 1, ""),
    ("squash", PAUSED, 2, None),
    ("rework", PAUSED, 2, None),
], ids=["squash-conflict", "rework-conflict", "other-refusal", "squash-paused", "rework-paused"])
def test_squash_jj_refusals(unit, capsys, method, answer, code, out):
    unit.jj.squash_out.return_value = "old" if method == "rework" else None
    err = unit.jj.JjError("refused")
    err.answer = answer
    getattr(unit.jj, method).side_effect = err
    with pytest.raises(SystemExit) as exc:
        cl.cmd_squash(unit.team, SimpleNamespace(zone="app", message=None, fixes=["f#1"]))
    cl.record_fixes.assert_not_called()
    cl.widen_zone_folder.assert_not_called()
    assert exc.value.code == code
    output = capsys.readouterr().out
    if out is None:
        assert "/x/zwt/b" in output.splitlines()[0]
        assert "  shared.txt" in output.splitlines()
    else:
        assert output == out


@pytest.mark.parametrize("rework", [False, True], ids=["first", "rework"])
def test_squash_named_set(unit, tmp_path, monkeypatch, capsys, rework):
    unit.team.dir = tmp_path
    (tmp_path / cl.SETS_FILE).write_text(json.dumps({"pair": {
        "members": [{"zone": "app", "wo": "wa"}, {"zone": "lib", "wo": "wb"}],
        "named": "2025-12-01T00:00:00+00:00", "squashed": {}, "g4": {}}}))
    unit.jj.squash_out.return_value = "old" if rework else None
    try:
        cl.cmd_squash(unit.team, SimpleNamespace(zone="app", message=None, fixes=[]))
    except SystemExit as exc:
        pytest.fail(f"squash exited {exc.code}")
    assert "fullchange" in capsys.readouterr().out


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q"]))
