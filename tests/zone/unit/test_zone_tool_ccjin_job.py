# codechi:test zit
import json
import sys

import pytest
from dan.zone.new_job import new_job
from dan.zone.run_here import _settle, run_here


@pytest.mark.parametrize("ccjin,wait,submitter", [
    pytest.param(True, None, None, id="ccjin-no-record-no-wait"),
    pytest.param(False, None, None, id="other-record-no-wait"),
    pytest.param(True, 0, 42, id="ccjin-wait-unlimited"),
    pytest.param(False, 5, 42, id="other-wait-bounded"),
])
def test_new_job(zone_ports, tmp_path, ccjin, wait, submitter):
    manifest = tmp_path / "team.toml"
    zone_ports.files.write_atomic(manifest, '[land]\nroot_files = ["jin.toml"]\n')
    if ccjin:
        zone_ports.env["CODETEAM_MANIFEST"] = str(manifest)
    else:
        zone_ports.env.pop("CODETEAM_MANIFEST", None)
    zone_ports.env["CODETEAM_WARMING"] = "1"
    job = new_job(tmp_path, {"class": "dev", "key": "", "cmd": ["test"], "flags": [], "wait": wait}, ports=zone_ports)
    assert job["record"] == (None if ccjin else str(tmp_path / ".test-record.json"))
    assert job["submitter"] == submitter


@pytest.mark.parametrize("ccjin,rc,state,result,exit_reason", [
    pytest.param(True, 0, "done", "PASS", None, id="ccjin-pass"),
    pytest.param(True, 1, "done", "FAIL", None, id="ccjin-fail"),
    pytest.param(True, 2, "broken", None, None, id="ccjin-no-verdict"),
    pytest.param(True, 8, "broken", None, None, id="ccjin-no-checks"),
    pytest.param(True, -9, "broken", None, "killed by SIGKILL", id="ccjin-signal"),
    pytest.param(False, 0, "done", None, None, id="other-no-record"),
])
def test_settle(zone_ports, tmp_path, ccjin, rc, state, result, exit_reason):
    manifest = tmp_path / "team.toml"
    zone_ports.files.write_atomic(manifest, '[land]\nroot_files = ["jin.toml"]\n')
    if ccjin:
        zone_ports.env["CODETEAM_MANIFEST"] = str(manifest)
    else:
        zone_ports.env.pop("CODETEAM_MANIFEST", None)
    job = {"ticket": "T", "kind": "run", "class": "dev", "state": "running", "submitted": 1,
           "key": "k", "command": [], "worktree": "/scratch", "test_flags": [], "record": None,
           "env": {"JOBENV_FAKE": "x"}}
    zone_ports.files.write_atomic(tmp_path / "T.json", json.dumps(job))
    _settle(tmp_path, "T", rc, ports=zone_ports)
    saved = json.loads(zone_ports.files.read_text(tmp_path / "T.json"))
    assert saved["state"] == state
    assert saved.get("result") == result
    assert saved["exit"] == rc
    if state == "broken":
        assert saved.get("reason")
    if exit_reason:
        assert saved.get("exit_reason") == exit_reason


def test_run_here_child_start_failure_with_zone_tool_error(zone_ports, tmp_path, monkeypatch):
    manifest = tmp_path / "team.toml"
    zone_ports.files.write_atomic(manifest, '[land]\nroot_files = ["jin.toml"]\n')
    zone_ports.env["CODETEAM_MANIFEST"] = str(manifest)
    monkeypatch.setattr(sys, "executable", str(tmp_path / "no-python"))
    ticket = "20261202-120000-abcdef"
    job = {"ticket": ticket, "kind": "run", "class": "dev", "state": "running", "submitted": 1,
           "key": "k", "command": [], "worktree": "/scratch", "test_flags": [], "record": None,
           "env": {"JOBENV_FAKE": "x"}}
    job_path = tmp_path / f"{ticket}.json"
    zone_ports.files.write_atomic(job_path, json.dumps(job))
    try:
        rc = run_here(tmp_path, ticket, "queue unavailable", ["--bogus-option", "--", "true"], ports=zone_ports)
    except SystemExit:
        rc = None
    assert rc == 2
    saved = json.loads(zone_ports.files.read_text(job_path))
    assert saved["state"] == "broken"
    assert saved["exit"] == 2
