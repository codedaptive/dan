"""Notification contracts for recheck failures across landing versions."""
import importlib
import json
import sys
from types import SimpleNamespace
from unittest.mock import Mock

import pytest


cl = importlib.import_module("land-v55-setup").load_entry("cl_v55_recheck_text")


@pytest.fixture
def team(tmp_path, monkeypatch):
    monkeypatch.setattr(cl, "load_findings", Mock(return_value=[]))
    monkeypatch.setattr(cl, "save_findings", Mock())
    monkeypatch.setattr(cl, "landing_fix_note", Mock(return_value=""))
    return SimpleNamespace(v55=True, manifest="<manifest>", dir=tmp_path, notify=Mock(),
                           c=lambda key, default: default)


@pytest.mark.parametrize("v55, command", [
    pytest.param(True, "codeteam-land <manifest> squash app --fixes feature#1", id="v55"),
    pytest.param(False, "codeteam-land <manifest> land <wo> --fixes feature#1", id="v54"),
])
def test_open_recheck_finding_text(team, v55, command):
    team.v55 = v55
    row = {"wo": "first", "overlapping": ["second"], "M": "1234567890abcdef"}
    cl.open_recheck_finding(team, row, {"zone": "app", "feature": "feature"},
                            {"name": "tests", "result": "fail", "tail": ["assertion failed"]}, "now")
    team.notify.assert_called_once()
    recipient, kind, text = team.notify.call_args.args
    assert (recipient, kind) == ("Coord-app", "REQUEST")
    assert command in text
    if v55:
        assert "land <wo>" not in text


@pytest.mark.parametrize("v55", [pytest.param(True, id="v55"), pytest.param(False, id="v54")])
def test_recheck_checkout_notice_text(team, v55):
    team.v55 = v55
    row = {"wo": "first", "overlapping": ["second"], "M": "1234567890abcdef"}
    (team.dir / "recheck.jsonl").write_text(json.dumps(row) + "\n")
    result = {"time": "now", "set": ["first", "second"], "error": "checkout failed"}
    cl.recheck_checkout_notice(team, row, result)
    team.notify.assert_called_once()
    recipient, kind, text = team.notify.call_args.args
    assert (recipient, kind) == ("orc", "NOTE")
    assert "first" in text and "second" in text
    if v55:
        assert "Stage 6 waits" not in text
    else:
        assert "Stage 6 waits for it" in text


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q"]))
