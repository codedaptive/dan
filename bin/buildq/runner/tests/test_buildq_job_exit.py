import json
from types import SimpleNamespace

import pytest

from buildq.runner import runner_reconcile


@pytest.mark.parametrize(
    "kind, child_exit, record, settled, state, exit_code, exit_reason, manifest, result, reason, stopped",
    [pytest.param(*row.values, None, None, None, None, id=row.id) for row in [
        pytest.param("run", 0, {"result": "PASS", "exit": 0}, False, "done", 0, None, id="child-pass"),
        pytest.param("run", 3, {"result": "FAIL", "exit": 3}, False, "done", 3, None, id="child-fail"),
        pytest.param("run", -9, None, False, "broken", -9, "killed by SIGKILL", id="child-signal"),
        pytest.param("run", 2, None, False, "broken", 2, None, id="child-no-record"),
        pytest.param("run", None, None, False, "broken", "unknown", "adopted", id="adopted-no-record"),
        pytest.param("slot", None, None, True, "done", 0, None, id="slot-already-settled"),
    ]] + [
        pytest.param("run", 0, None, False, "done", 0, None, ["jin.toml"], "PASS", None, None, id="ccjin-pass"),
        pytest.param("run", 0, {"result": "FAIL", "exit": 3, "cpu_seconds": 1, "seconds": 1}, False,
                     "done", 0, None, ["jin.toml"], "PASS", None, None, id="ccjin-record-disagrees"),
        pytest.param("run", 1, None, False, "done", 1, None, ["jin.toml"], "FAIL", None, None, id="ccjin-fail"),
        pytest.param("run", 2, None, False, "broken", 2, None, ["jin.toml"], None,
                     runner_reconcile.CCJIN_NO_VERDICT, None, id="ccjin-no-verdict"),
        pytest.param("run", -9, None, False, "broken", -9, "killed by SIGKILL", ["jin.toml"], None,
                     runner_reconcile.CCJIN_NO_VERDICT, None, id="ccjin-signal"),
        pytest.param("run", None, None, False, "broken", "unknown", "adopted", ["jin.toml"], None,
                     runner_reconcile.CCJIN_NO_VERDICT, None, id="ccjin-adopted"),
        pytest.param("run", 0, None, False, "broken", 0, None, ["jin.toml"], None,
                     "hung: silent idle run", 20, id="ccjin-hung"),
        pytest.param("run", 0, None, False, "broken", 0, None, ["other.toml"], None, None, None,
                     id="manifest-without-jin"),
        pytest.param("run", 0, None, False, "broken", 0, None, None, None, None, None, id="non-ccjin"),
    ],
)
def test_reconcile_job_exit(buildq, monkeypatch, tmp_path, kind, child_exit, record, settled,
                            state, exit_code, exit_reason, manifest, result, reason, stopped):
    q = tmp_path / "queue"
    q.mkdir()
    record_path = tmp_path / "record.json"
    job = {"ticket": "T", "kind": kind, "class": "dev", "state": "running", "key": "one zone/tests",
           "command": ["swift", "test"], "submitted": 0, "started": 0, "tool": "swift",
           "env": {}, "pid": 999999, "record": str(record_path), "exit": None, "exit_reason": None}
    if manifest is not None:
        manifest_path = tmp_path / "team.toml"
        manifest_path.write_text(f"[land]\nroot_files = {json.dumps(manifest)}\n")
        job["env"] = {"CODETEAM_MANIFEST": str(manifest_path)}
    if stopped is not None:
        job.update(stopped=stopped, reason=reason)
    (q / "T.json").write_text(json.dumps(job))
    if record is not None:
        record_path.write_text(json.dumps(record))
    runner = buildq.Runner(q, tmp_path / "queue.toml")
    runner.jobs = {j["ticket"]: j for j in runner.queue.all()}
    if child_exit is not None:
        runner.children["T"] = SimpleNamespace(poll=lambda: child_exit)
    if settled:
        job.update(state="done", exit=0, exit_reason=None)
        (q / "T.json").write_text(json.dumps(job))
    monkeypatch.setattr(runner_reconcile, "pid_alive", lambda pid, started=None: False)
    monkeypatch.setattr(runner_reconcile.codeteam_hang, "_process_table", lambda: {})

    runner.reconcile()

    saved = runner.queue.read("T")
    if manifest == ["jin.toml"]:
        assert not runner.history.path.exists() or not runner.history.path.read_text().splitlines()
    assert (saved["state"], saved["exit"]) == (state, exit_code)
    if result is not None:
        assert saved["result"] == result
    if reason is not None:
        assert saved["reason"] == reason
    if exit_reason == "adopted":
        assert "adopted" in saved["exit_reason"]
    else:
        assert saved.get("exit_reason") == exit_reason


@pytest.mark.parametrize("kind, initial_state, fallback, expected_state, expected_start, reason", [
    pytest.param("run", "running", False, "broken", 101.5, "process gone without a fresh record", id="adopted-reused"),
    pytest.param("run", "running", True, "running", None, None, id="fallback-running"),
    pytest.param("slot", "queued", False, "broken", 10.5, "submitter gone before start", id="submitter-reused"),
    pytest.param("slot", "running", False, "done", 10.5, None, id="running-slot-reused"),
])
def test_reconcile_reused_pid(buildq, monkeypatch, tmp_path, kind, initial_state, fallback,
                              expected_state, expected_start, reason):
    q = tmp_path / "queue"
    q.mkdir()
    job = {"ticket": "T", "kind": kind, "class": "dev", "state": initial_state, "key": "one zone/tests",
           "command": ["swift", "test"], "submitted": 10.5, "started": 100.5, "tool": "swift",
           "env": {}, "pid": 999999, "record": None, "fallback": fallback}
    (q / "T.json").write_text(json.dumps(job))
    runner = buildq.Runner(q, tmp_path / "queue.toml")
    runner.jobs = {"T": job}
    starts = []

    def alive(pid, started=None):
        starts.append(started)
        return started is None

    monkeypatch.setattr(runner_reconcile, "pid_alive", alive)
    monkeypatch.setattr(runner_reconcile, "ps_command", lambda pid: "swift test")
    monkeypatch.setattr(runner_reconcile.codeteam_hang, "_process_table", lambda: {})
    monkeypatch.setattr(runner_reconcile.codeteam_hang, "tree_cpu", lambda *args, **kwargs: {})
    runner.reconcile()
    saved = runner.queue.read("T")
    assert saved["state"] == expected_state
    assert starts == [expected_start]
    if reason is not None:
        assert saved["reason"] == reason
    if expected_state != "running":
        assert saved["exit"] == "unknown"
    if kind == "run" and not fallback:
        assert "adopted" in saved["exit_reason"]
    if kind == "slot" and initial_state == "running":
        assert "reused" in saved["exit_reason"]
