# codechi:test zit
import fcntl
import json
import os
import subprocess
import sys

import pytest
from dan.paths.env_name import env_name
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


@pytest.mark.parametrize("items, maximum, expected, ordered", [
    pytest.param((("done", 0), ("done", 1)), "0", 1,
                 ["zone-test: PASS (exit 0)", "zone-test: FAIL (exit 1)"], id="done-pass-then-fail-unlimited"),
    pytest.param((("done", 0), ("done", 1)), "auto", 1,
                 ["zone-test: PASS (exit 0)", "zone-test: FAIL (exit 1)"], id="done-pass-then-fail-auto"),
    pytest.param((("queued", 0),), "1", 4,
                 ["WAITING: zone-tool job wait 20260101-000000-000001"], id="queued-deadline-expired"),
    pytest.param((("queued", 0), ("done", 1)), "1", 1,
                 ["output-1", "zone-test: FAIL (exit 1)", "WAITING: zone-tool job wait 20260101-000000-000001"],
                 id="queued-then-failed-first-nonzero"),
    pytest.param((("broken", 3), ("done", 1)), "1", 3,
                 ["BROKEN: fixture (exit 3)", "zone-test: FAIL (exit 1)"], id="broken-then-fail"),
    pytest.param((("queued", 0), ("queued", 0)), "1", 4,
                 ["WAITING: zone-tool job wait 20260101-000000-000001",
                  "WAITING: zone-tool job wait 20260101-000000-000002"], id="two-queued"),
    pytest.param((8, ("queued", 0)), "1", 8,
                 ["WAITING: zone-tool job wait 20260101-000000-000002"], id="code-eight-then-queued"),
    pytest.param((("queued", 0), ("done", 0)), "1", 4,
                 ["output-1", "zone-test: PASS (exit 0)", "WAITING: zone-tool job wait 20260101-000000-000001"],
                 id="queued-then-pass"),
    pytest.param((("queued", 0), ("done", 1), ("done", 0), ("queued", 0)), "0", 1,
                 ["output-1", "zone-test: FAIL (exit 1)", "output-2", "zone-test: PASS (exit 0)",
                  "WAITING: zone-tool job wait 20260101-000000-000001",
                  "WAITING: zone-tool job wait 20260101-000000-000004"], id="unlimited-queued-then-fail"),
    pytest.param((("missing", 0), ("queued", 0)), "0", 2,
                 ["WAITING: zone-tool job wait 20260101-000000-000002"], id="unlimited-missing-then-queued"),
    pytest.param((("broken", 3), ("done", 1), ("queued", 0)), "0", 3,
                 ["BROKEN: fixture (exit 3)", "output-1", "zone-test: FAIL (exit 1)",
                  "WAITING: zone-tool job wait 20260101-000000-000003"], id="unlimited-broken-then-queued"),
    pytest.param((8, ("queued", 0)), "0", 8,
                 ["WAITING: zone-tool job wait 20260101-000000-000002"], id="unlimited-code-eight-then-queued"),
    pytest.param((("done", 0), ("done", 0)), "0", 0,
                 ["output-0", "zone-test: PASS (exit 0)", "output-1", "zone-test: PASS (exit 0)"],
                 id="unlimited-two-passing"),
])
def test_zone_tool_wait_all(root, tmp_path, items, maximum, expected, ordered):
    queue = tmp_path / "queue"
    queue.mkdir()
    args = []
    for index, item in enumerate(items):
        if isinstance(item, int):
            args.append(str(item))
            continue
        state, exit_code = item
        ticket = f"20260101-000000-{index + 1:06d}"
        args.append(ticket)
        if state == "missing":
            continue
        job = {"ticket": ticket, "kind": "run", "class": "dev", "state": state, "submitted": 1,
               "key": "k", "command": [], "worktree": str(tmp_path), "test_flags": [], "record": None,
               "exit": exit_code, "reason": "fixture", "tool": str(root / "bin/zone-tool"), "env": {}}
        (queue / f"{ticket}.json").write_text(json.dumps(job))
        (queue / f"{ticket}.log").write_text(f"output-{index}\n")
    env = os.environ.copy()
    env[env_name("CODETEAM_QUEUE_DIR")] = str(queue)
    (queue.parent / "queue-runner.json").write_text(json.dumps({"beat": 4102444800}))
    with (queue / ".runner.lock").open("w") as lock:
        lock.write("4102444800\n")
        lock.flush()
        fcntl.flock(lock, fcntl.LOCK_EX)
        try:
            result = subprocess.run([sys.executable, str(root / "bin/zone-tool"), "job", "wait-all",
                                     "--since", "1", "--max", maximum, *args],
                                    cwd=tmp_path, env=env, text=True, capture_output=True, timeout=30)
        except subprocess.TimeoutExpired:
            pytest.fail("zone-tool job wait-all did not return after a settled non-zero item")
    assert result.returncode == expected, (result.stdout, result.stderr)
    lines = result.stdout.splitlines()
    if items == (("done", 0), ("done", 1)):
        assert lines == ["output-0", "zone-test: PASS (exit 0)", "output-1", "zone-test: FAIL (exit 1)"]
    if ("missing", 0) in items:
        assert "no such job 20260101-000000-000001" in result.stdout + result.stderr
    assert all(lines.count(line) == ordered.count(line) for line in set(ordered))
    assert sum(line.startswith("WAITING: queued, ") for line in lines) == sum(
        isinstance(item, tuple) and item[0] == "queued" for item in items
    )
    position = 0
    for line in ordered:
        position = lines.index(line, position) + 1
    if ordered[-1].startswith("WAITING:"):
        assert lines[-1] == ordered[-1]
