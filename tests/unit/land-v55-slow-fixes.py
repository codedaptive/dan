"""Slow follow-ups in squash fixes and their publish-time closure."""
import contextlib
import importlib.machinery
import importlib.util
import json
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock, Mock, call, patch

import pytest

loader = importlib.machinery.SourceFileLoader(
    "cl_slow_fixes", str(Path(__file__).resolve().parents[2] / "bin/codeteam-land")
)
spec = importlib.util.spec_from_loader(loader.name, loader)
cl = importlib.util.module_from_spec(spec)
with patch.object(subprocess, "run", return_value=SimpleNamespace(stdout="", returncode=0)):
    loader.exec_module(cl)


@pytest.fixture
def unit(monkeypatch):
    events = []
    path = Mock()
    path.is_file.return_value = True
    path.read_text.return_value = json.dumps({"change": ["f#1"]})
    directory = MagicMock()
    directory.__truediv__.return_value = path
    team = SimpleNamespace(dir=directory, repo="fake-repo", m={"base": "main"})
    made = SimpleNamespace(change_id="change", commit_id="commit", conflicted=False)
    jj = SimpleNamespace(
        zit_lock=Mock(return_value=contextlib.nullcontext()),
        squash_out=Mock(return_value=None), squash=Mock(return_value=made),
        rework=Mock(return_value=made),
    )

    class Lock(contextlib.nullcontext):
        def __exit__(self, *args):
            events.append("unlock")
            return super().__exit__(*args)

    def die(message, code):
        print(message, file=sys.stderr)
        raise SystemExit(code)

    def close_slow(*args):
        events.append("close_slow")

    def load_slow(*args):
        events.append("load_slow")
        return []

    for name, value in {
        "codeteam_jj": jj,
        "require_v55": Mock(),
        "existing_zone_folder": Mock(return_value="fake-folder"),
        "jj_config": Mock(return_value="fake-config"),
        "jj_failures": Mock(side_effect=lambda *args: contextlib.nullcontext()),
        "record_fixes": Mock(),
        "die": die,
        "slow_tests_path": Mock(return_value="/x/slow-tests.json"),
        "load_slow_tests": Mock(side_effect=load_slow),
        "close_slow_followups": Mock(side_effect=close_slow),
        "FindingsLock": Mock(side_effect=lambda *args: Lock()),
        "find_finding": Mock(return_value=None),
        "update_finding": Mock(),
        "save_record": Mock(),
        "now": Mock(return_value="the-time"),
    }.items():
        monkeypatch.setattr(cl, name, value)
    monkeypatch.setattr(subprocess, "run", Mock(side_effect=AssertionError("unexpected subprocess")))
    return SimpleNamespace(team=team, path=path, jj=jj, events=events)


@pytest.mark.parametrize("entries", [[], [{"id": "slow#2", "state": "closed"}]])
def test_squash_rejects_missing_or_closed_slow_followup_before_jj(unit, entries, capsys):
    cl.load_slow_tests.side_effect = None
    cl.load_slow_tests.return_value = entries
    with pytest.raises(SystemExit) as exc:
        cl.cmd_squash(unit.team, SimpleNamespace(zone="app", message=None, fixes=["slow#2"]))
    assert exc.value.code == 1
    assert capsys.readouterr().err == (
        "squash app --fixes slow#2: no open slow-tests follow-up slow#2 (/x/slow-tests.json)\n"
    )
    cl.find_finding.assert_not_called()
    unit.jj.zit_lock.assert_not_called()
    unit.jj.squash_out.assert_not_called()
    unit.jj.squash.assert_not_called()


@pytest.mark.parametrize("rework", [False, True])
def test_squash_records_open_mixed_fixes_in_order(unit, rework):
    cl.find_finding.return_value = {"state": "open"}
    cl.load_slow_tests.side_effect = None
    cl.load_slow_tests.return_value = [{"id": "slow#2", "state": "open"}]
    unit.jj.squash_out.return_value = "out" if rework else None
    cl.cmd_squash(unit.team, SimpleNamespace(zone="app", message=None, fixes=["f#1", "slow#2"]))
    cl.record_fixes.assert_called_once_with(unit.team, "change", ["f#1", "slow#2"])
    cl.find_finding.assert_called_once_with(unit.team, "f#1")
    cl.load_slow_tests.assert_called_with(unit.team)


def test_squash_still_rejects_closed_finding_with_slow_followup(unit, capsys):
    cl.load_slow_tests.side_effect = None
    cl.load_slow_tests.return_value = [{"id": "slow#2", "state": "open"}]
    cl.find_finding.side_effect = lambda team, fid: {"state": "open"} if fid == "slow#2" else {"state": "closed"}
    with pytest.raises(SystemExit) as exc:
        cl.cmd_squash(unit.team, SimpleNamespace(zone="app", message=None, fixes=["slow#2", "f#1"]))
    assert exc.value.code == 1
    assert capsys.readouterr().err == "squash app --fixes f#1: no open finding f#1 (see findings --open)\n"
    cl.find_finding.assert_called_once_with(unit.team, "f#1")
    unit.jj.zit_lock.assert_not_called()
    unit.jj.squash_out.assert_not_called()
    unit.jj.squash.assert_not_called()


def test_close_mixed_fixes_calls_slow_once_after_unlock(unit):
    unit.path.read_text.return_value = json.dumps({"change": ["slow#2", "f#1", "slow#4"], "other": ["f#9"]})
    cl.find_finding.side_effect = lambda team, fid: {"state": "open"} if fid == "f#1" else None
    cl.close_fixes(unit.team, "change")
    cl.close_slow_followups.assert_called_once_with(
        unit.team, {"wo": "change", "slow_fixes": ["slow#2", "slow#4"]}, "the-time"
    )
    assert unit.events.index("unlock") < unit.events.index("close_slow")
    cl.find_finding.assert_called_once_with(unit.team, "f#1")
    cl.update_finding.assert_called_once_with(unit.team, "f#1", state="closed", fixed_by="change", closed="the-time")
    cl.save_record.assert_called_once_with(unit.path, {"other": ["f#9"]})


def test_close_returns_findings_then_only_slow_ids_closed_by_this_change(unit):
    unit.path.read_text.return_value = json.dumps({
        "change": ["slow#4", "f#1", "slow#2", "slow#3", "slow#5", "f#9"]
    })
    cl.find_finding.side_effect = lambda team, fid: {"state": "open"} if fid == "f#1" else None

    def after_close(team):
        unit.events.append("load_slow")
        return [
            {"id": "slow#2", "state": "closed", "closed_by": "change"},
            {"id": "slow#3", "state": "closed", "closed_by": "other"},
            {"id": "slow#4", "state": "closed", "closed_by": "change"},
            {"id": "slow#5", "state": "open", "closed_by": "change"},
        ]

    cl.load_slow_tests.side_effect = after_close
    assert cl.close_fixes(unit.team, "change") == ["f#1", "slow#4", "slow#2"]
    assert unit.events.index("close_slow") < unit.events.index("load_slow")
    assert cl.find_finding.call_args_list == [call(unit.team, "f#1"), call(unit.team, "f#9")]
    cl.update_finding.assert_called_once_with(unit.team, "f#1", state="closed", fixed_by="change", closed="the-time")


def test_close_without_slow_ids_does_not_close_or_load_slow_followups(unit):
    cl.find_finding.return_value = {"state": "open"}
    assert cl.close_fixes(unit.team, "change") == ["f#1"]
    cl.close_slow_followups.assert_not_called()
    cl.load_slow_tests.assert_not_called()
    cl.update_finding.assert_called_once_with(unit.team, "f#1", state="closed", fixed_by="change", closed="the-time")


def test_close_missing_entry_does_not_write_or_close_anything(unit):
    unit.path.read_text.return_value = json.dumps({"other": ["slow#2"]})
    assert cl.close_fixes(unit.team, "change") == []
    cl.save_record.assert_not_called()
    cl.find_finding.assert_not_called()
    cl.update_finding.assert_not_called()
    cl.close_slow_followups.assert_not_called()
    cl.load_slow_tests.assert_not_called()
    cl.now.assert_not_called()


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q"]))
