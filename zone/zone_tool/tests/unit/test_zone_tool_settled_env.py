import json

import pytest

from zone_tool.update_job import update_job
from zone_tool.write_job import write_job


def job(state):
    return {"ticket": "T", "kind": "run", "class": "dev", "state": state, "submitted": 1,
            "key": "k", "command": [], "worktree": "/scratch", "test_flags": [], "record": None,
            "env": {"JOBENV_FAKE": "x"}}


def read(q):
    return json.loads((q / "T.json").read_text())


@pytest.mark.parametrize("state", ["done", "broken"])
def test_update_job_settled_state_writes_empty_env(tmp_path, state):
    (tmp_path / "T.json").write_text(json.dumps(job("running")))
    update_job(tmp_path, "T", state=state, reason="example")
    saved = read(tmp_path)
    assert saved["state"] == state
    assert saved["env"] == {}
    assert saved["reason"] == "example"


def test_cancel_queued_job_writes_empty_env(zt, tmp_path, monkeypatch, capsys):
    (tmp_path / "T.json").write_text(json.dumps(job("queued")))
    monkeypatch.setenv("CODETEAM_QUEUE_DIR", str(tmp_path))
    assert zt.cmd_job_cancel(["T"]) == 0
    assert capsys.readouterr().out == "T: cancelled\n"
    saved = read(tmp_path)
    assert saved["state"] == "broken"
    assert saved["reason"] == "cancelled"
    assert saved.get("exit") == "unknown"
    assert saved.get("exit_reason") == "cancelled"
    assert saved["env"] == {}


@pytest.mark.parametrize("state", ["queued", "running"])
def test_write_unsettled_job_keeps_env(tmp_path, state):
    write_job(tmp_path, job(state))
    assert read(tmp_path)["env"] == {"JOBENV_FAKE": "x"}
