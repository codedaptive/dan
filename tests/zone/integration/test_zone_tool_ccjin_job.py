# codechi:test zit
import json

import pytest
from dan.paths.env_name import env_name
from dan.zone.new_job import new_job
from dan.zone.run_here import _settle, fallback_child, run_here


@pytest.mark.parametrize("ccjin", [
    pytest.param(True, id="ccjin-no-record"),
    pytest.param(False, id="other-record"),
])
def test_new_job(zone_ports, tmp_path, ccjin):
    manifest = tmp_path / "team.toml"
    zone_ports.files.write_atomic(manifest, '[land]\njin = 2\nroot_files = ["jin.toml"]\n')
    if ccjin:
        zone_ports.env[env_name("CODETEAM_MANIFEST")] = str(manifest)
    else:
        zone_ports.env.pop(env_name("CODETEAM_MANIFEST"), None)
    zone_ports.env[env_name("CODETEAM_WARMING")] = "1"
    job = new_job(tmp_path, {"class": "dev", "key": "", "cmd": ["test"], "flags": [], "wait": None}, ports=zone_ports)
    assert job["record"] == (None if ccjin else str(tmp_path / ".test-record.json"))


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
    zone_ports.files.write_atomic(manifest, '[land]\njin = 2\nroot_files = ["jin.toml"]\n')
    if ccjin:
        zone_ports.env[env_name("CODETEAM_MANIFEST")] = str(manifest)
    else:
        zone_ports.env.pop(env_name("CODETEAM_MANIFEST"), None)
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


def test_run_here_child_start_failure_with_zone_tool_error(zone_ports, tmp_path):
    manifest = tmp_path / "team.toml"
    zone_ports.files.write_atomic(manifest, '[land]\njin = 2\nroot_files = ["jin.toml"]\n')
    zone_ports.env[env_name("CODETEAM_MANIFEST")] = str(manifest)
    zone_ports.which = lambda name, path=None: str(tmp_path / "no-slot") if name == "codeteam-slot" else None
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
    assert "could not start" in saved["reason"]


@pytest.mark.parametrize("proof,expected_rc,expected_lines", [
    pytest.param(
        {"exit": 0, "inventory": 1, "answered": 0, "ran": 1, "remaining": 0,
         "tests": [{"test": "unit/example", "outcome": "pass", "result_id": "result-pass",
                    "seconds": 0.1, "answered": False, "disputed": False}],
         "refusal": None, "findings": [], "feedback": []},
        0, ["ccjin prove --level zut", "unit/example  pass  result-pass",
            "ccjin prove: exit 0, inventory 1, answered 0, ran 1, remaining 0"], id="pass-exit-0"),
    pytest.param(
        {"exit": 1, "inventory": 1, "answered": 0, "ran": 1, "remaining": 0,
         "tests": [{"test": "unit/example", "outcome": "fail", "result_id": "result-fail",
                    "seconds": 0.1, "answered": False, "disputed": False}],
         "refusal": None, "findings": [], "feedback": []},
        1, ["ccjin prove --level zut", "unit/example  fail  result-fail",
            "ccjin prove: exit 1, inventory 1, answered 0, ran 1, remaining 0"], id="fail-exit-1"),
    pytest.param(
        {"exit": 3, "inventory": 0, "answered": 0, "ran": 0, "remaining": 0,
         "tests": [], "refusal": "not declared", "findings": [], "feedback": []},
        2, ["ccjin prove --level zut", "ccjin prove: exit 3, inventory 0, answered 0, ran 0, remaining 0",
            "ccjin prove refused: not declared"], id="refused-exit-3"),
])
def test_fallback_child_prints_ccjin_proof(zone_ports, tmp_path, monkeypatch, capsys, proof, expected_rc, expected_lines):
    p = zone_ports
    p.proc.files = p.files
    manifest = tmp_path / "team.toml"
    p.files.write_atomic(manifest, '[land]\njin = 2\n')
    p.env[env_name("CODETEAM_MANIFEST")] = str(manifest)
    ticket = "20261202-120000-abcdef"
    p.env[env_name("CODETEAM_BUILDQ_TICKET")] = ticket
    q = p.queue
    p.files.ensure_folder(q)
    job = {"ticket": ticket, "kind": "run", "class": "dev", "state": "running", "submitted": 1,
           "key": "k", "command": [], "worktree": str(p.cwd), "test_flags": [], "record": None,
           "fallback": True, "pid": p.pid, "pid_stamp": p.clock.now()}
    p.files.write_atomic(q / f"{ticket}.json", json.dumps(job))
    monkeypatch.setattr(p.jin, "prove", lambda *args, **kwargs: proof)
    rc = fallback_child(str(q), ticket, ["--", "true"], ports=p)
    output = capsys.readouterr().out.splitlines()
    log = q / f"{ticket}.log"
    log_lines = p.files.read_text(log).splitlines() if p.files.exists(log) else []
    assert rc == expected_rc
    assert output == expected_lines
    assert not any(line.startswith("{") for line in output + log_lines)
