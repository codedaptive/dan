import importlib
import json
import os
from types import SimpleNamespace

import pytest

setup = importlib.import_module("land-v55-setup")
cl = setup.load_entry("cl_v55_sent_back_drop_zit")
pytestmark = pytest.mark.skipif(
    os.environ.get("CODETEAM_TEST_GROUP", "unit") != "integration",
    reason="zone integration group only",
)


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
