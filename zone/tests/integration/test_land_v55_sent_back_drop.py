import importlib
import json
import os
from pathlib import Path
from types import SimpleNamespace

import pytest

setup = importlib.import_module("land-v55-setup")
cl = setup.load_entry("cl_v55_sent_back_drop_zit")
pytestmark = pytest.mark.skipif(
    os.environ.get("CODETEAM_TEST_GROUP", "unit") != "integration",
    reason="zone integration group only",
)
# send-back's unit fixture and args, as test_land_v55_send_back_history.py takes them: the real record readers.
UNIT_TESTS = Path(__file__).resolve().parents[3] / "tests/unit/land-v55-send-back.py"
send_back = setup.load_entry("sent_back_drop_send_back_tests", UNIT_TESTS, run=None)
unit = send_back.unit


@pytest.fixture
def record(tmp_path):
    team = SimpleNamespace(v55=True, dir=tmp_path)
    path = tmp_path / "sent-back" / "abcdefghijklmnopqrstuvwxyzabcdef.json"
    path.parent.mkdir()
    path.write_text(json.dumps({
        "change_id": "abcdefghijklmnopqrstuvwxyzabcdef", "commit_id": "c2", "zone": "app",
        "time": "2026-11-14T10:00:00-06:00", "previous_approval": None,
        "findings": [{"where": "b:2", "severity": 1, "what": "second"}],
        "earlier": [{"commit_id": "c1", "zone": "cli", "time": "2026-11-14T09:00:00-06:00",
                     "previous_approval": None,
                     "findings": [{"where": "a:1", "severity": 2, "what": "first"}]}],
    }))
    return team, path


def test_sent_back_drop_keeps_earlier_round_open(record, monkeypatch):
    team, path = record
    before = json.loads(path.read_text())
    monkeypatch.setenv("CODETEAM_SESSION", "Kong")
    monkeypatch.setattr(cl, "now", lambda: "drop-time")
    cl.cmd_sent_back_drop(team, SimpleNamespace(change="abcdefghijklmnopqrstuvwxyzabcdef", reason="filed in error"))
    assert json.loads(path.read_text()) == {
        **before, "dropped": {"by": "Kong", "reason": "filed in error", "time": "drop-time"}}
    assert cl.sent_back_open(team, None) == [
        {"change_id": "abcdefghijklmnopqrstuvwxyzabcdef", "commit_id": "c1", "zone": "cli", "where": "a:1",
         "severity": 2, "what": "first", "time": "2026-11-14T09:00:00-06:00"}]


def test_sent_back_again_keeps_dropped_round_closed(unit):
    sc = send_back.cl
    sc.cmd_send_back(unit.team, send_back.args())
    sc.cmd_sent_back_drop(unit.team, SimpleNamespace(change="fullchange", reason="filed in error"))
    unit.resolve.return_value = ("fullchange", "secondcommit")
    sc.now.return_value = "second-time"
    sc.cmd_send_back(unit.team, send_back.args([["c.py:7", "3", "third"]], commit="secondcommit"))
    assert sc.sent_back_open(unit.team, None) == [
        {"change_id": "fullchange", "commit_id": "secondcommit", "zone": "app", "where": "c.py:7", "severity": 3,
         "what": "third", "time": "second-time"}]


@pytest.mark.parametrize("reason", [[], ["--reason", ""], ["--reason", " \t"]], ids=["missing", "empty", "blank"])
def test_sent_back_drop_requires_reason(record, capsys, reason):
    _, path = record
    before = path.read_bytes()
    with pytest.raises(SystemExit) as exc:
        cl.main(["manifest.toml", "sent-back-drop", "abcdefghijklmnopqrstuvwxyzabcdef", *reason])
    assert exc.value.code == 2
    assert path.read_bytes() == before
    error = capsys.readouterr().err
    assert "--reason" in error and "required" in error
