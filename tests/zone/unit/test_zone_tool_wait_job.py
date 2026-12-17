# codechi:test zit
import json

import pytest
from dan.zone.wait_job import wait_job


@pytest.mark.parametrize(
    "exit_code,reason,exit_reason,exit_text",
    [
        (8, "ccjin gave no pass or fail verdict", None, "exit 8"),
        (-9, "process gone without a fresh record", "killed by SIGKILL", "exit -9, killed by SIGKILL"),
    ],
    ids=["no-verdict", "sigkill"],
)
def test_wait_job_broken_reports_exit(zone_ports, tmp_path, capsys, exit_code, reason, exit_reason, exit_text):
    job = {
        "ticket": "T", "kind": "run", "class": "dev", "state": "broken", "submitted": 1,
        "key": "k", "command": [], "worktree": "/scratch", "test_flags": [], "record": None,
        "reason": reason, "exit": exit_code,
    }
    if exit_reason is not None:
        job["exit_reason"] = exit_reason
    zone_ports.files.write_atomic(tmp_path / "T.json", json.dumps(job))

    code, returned_job = wait_job(tmp_path, "T", 1, ports=zone_ports)

    assert code == 3
    assert returned_job == job
    line = capsys.readouterr().out.splitlines()[0]
    assert line.startswith(f"BROKEN: {reason}")
    assert exit_text in line
