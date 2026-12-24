# codechi:test zit
import json

import pytest
from dan.paths.env_name import env_name
from dan.zone.cmd_job_cancel import cmd_job_cancel
from dan.zone.update_job import update_job


def job(state):
    return {"ticket": "T", "kind": "run", "class": "dev", "state": state, "submitted": 1,
            "key": "k", "command": [], "worktree": "/scratch", "test_flags": [], "record": None,
            "env": {"JOBENV_FAKE": "x"}}


def read(q, zone_ports):
    return json.loads(zone_ports.files.read_text(q / "T.json"))


@pytest.mark.parametrize("state", ["done", "broken"])
def test_update_job_settled_state_writes_empty_env(zone_ports, tmp_path, state):
    zone_ports.files.write_atomic(tmp_path / "T.json", json.dumps(job("running")))
    update_job(tmp_path, "T", state=state, reason="example", ports=zone_ports)
    saved = read(tmp_path, zone_ports)
    assert saved["state"] == state
    assert saved["env"] == {}
    assert saved["reason"] == "example"


def test_cancel_queued_job_writes_empty_env(zone_ports, tmp_path, capsys):
    zone_ports.files.write_atomic(tmp_path / "T.json", json.dumps(job("queued")))
    zone_ports.env[env_name("CODETEAM_QUEUE_DIR")] = str(tmp_path)
    assert cmd_job_cancel(["T"], ports=zone_ports) == 0
    assert capsys.readouterr().out == "T: cancelled\n"
    saved = read(tmp_path, zone_ports)
    assert saved["state"] == "broken"
    assert saved["reason"] == "cancelled"
    assert saved.get("exit") == "unknown"
    assert saved.get("exit_reason") == "cancelled"
    assert saved["env"] == {}


@pytest.mark.parametrize("state", ["queued", "running"])
def test_write_unsettled_job_keeps_env(zone_ports, tmp_path, state):
    zone_ports.rules.store_job(zone_ports, tmp_path, "T", job(state))
    assert read(tmp_path, zone_ports)["env"] == {"JOBENV_FAKE": "x"}
