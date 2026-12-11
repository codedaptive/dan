import json
import sys

import pytest

from zone_tool.new_job import new_job
from zone_tool.run_here import _settle, run_here


@pytest.mark.parametrize("ccjin", [
    pytest.param(True, id="ccjin-no-record"),
    pytest.param(False, id="other-record"),
])
def test_new_job(tmp_path, monkeypatch, ccjin):
    manifest = tmp_path / "team.toml"
    manifest.write_text('[land]\nroot_files = ["jin.toml"]\n')
    if ccjin:
        monkeypatch.setenv("CODETEAM_MANIFEST", str(manifest))
    else:
        monkeypatch.delenv("CODETEAM_MANIFEST", raising=False)
    monkeypatch.setenv("CODETEAM_WARMING", "1")
    job = new_job(tmp_path, {"class": "dev", "key": "", "cmd": ["test"], "flags": []})
    assert job["record"] == (None if ccjin else str(tmp_path / ".test-record.json"))


@pytest.mark.parametrize("ccjin,rc,state,result,exit_reason", [
    pytest.param(True, 0, "done", "PASS", None, id="ccjin-pass"),
    pytest.param(True, 1, "done", "FAIL", None, id="ccjin-fail"),
    pytest.param(True, 2, "broken", None, None, id="ccjin-no-verdict"),
    pytest.param(True, 8, "broken", None, None, id="ccjin-no-checks"),
    pytest.param(True, -9, "broken", None, "killed by SIGKILL", id="ccjin-signal"),
    pytest.param(False, 0, "done", None, None, id="other-no-record"),
])
def test_settle(tmp_path, monkeypatch, ccjin, rc, state, result, exit_reason):
    manifest = tmp_path / "team.toml"
    manifest.write_text('[land]\nroot_files = ["jin.toml"]\n')
    if ccjin:
        monkeypatch.setenv("CODETEAM_MANIFEST", str(manifest))
    else:
        monkeypatch.delenv("CODETEAM_MANIFEST", raising=False)
    job = {"ticket": "T", "kind": "run", "class": "dev", "state": "running", "submitted": 1,
           "key": "k", "command": [], "worktree": "/scratch", "test_flags": [], "record": None,
           "env": {"JOBENV_FAKE": "x"}}
    (tmp_path / "T.json").write_text(json.dumps(job))
    _settle(tmp_path, "T", rc)
    saved = json.loads((tmp_path / "T.json").read_text())
    assert saved["state"] == state
    assert saved.get("result") == result
    assert saved["exit"] == rc
    if state == "broken":
        assert saved.get("reason")
    if exit_reason:
        assert saved.get("exit_reason") == exit_reason


def test_run_here_child_start_failure_with_zone_tool_error(tmp_path, monkeypatch):
    manifest = tmp_path / "team.toml"
    manifest.write_text('[land]\nroot_files = ["jin.toml"]\n')
    monkeypatch.setenv("CODETEAM_MANIFEST", str(manifest))
    monkeypatch.setattr(sys, "executable", str(tmp_path / "no-python"))
    ticket = "20261202-120000-abcdef"
    job = {"ticket": ticket, "kind": "run", "class": "dev", "state": "running", "submitted": 1,
           "key": "k", "command": [], "worktree": "/scratch", "test_flags": [], "record": None,
           "env": {"JOBENV_FAKE": "x"}}
    job_path = tmp_path / f"{ticket}.json"
    job_path.write_text(json.dumps(job))
    try:
        rc = run_here(tmp_path, ticket, "queue unavailable", ["--bogus-option", "--", "true"])
    except SystemExit:
        rc = None
    assert rc == 2
    saved = json.loads(job_path.read_text())
    assert saved["state"] == "broken"
    assert saved["exit"] == 2
