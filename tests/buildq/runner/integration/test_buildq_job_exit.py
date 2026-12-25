# codechi:test zit
import json

import pytest
from dan.buildq.runner import runner_reconcile
from dan.buildq.runner.runner import Runner
from dan.paths.env_name import env_name
from dan.testing.buildq import child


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
        pytest.param("run", 0, None, False, "broken", 0, None, ["jin.toml"], None,
                     "hung: silent idle run", 20, id="ccjin-hung"),
        pytest.param("run", 0, None, False, "broken", 0, None, ["other.toml"], None, None, None,
                     id="manifest-without-jin"),
        pytest.param("run", 0, None, False, "broken", 0, None, None, None, None, None, id="non-ccjin"),
    ],
)
def test_reconcile_job_exit(ports, monkeypatch, tmp_path, kind, child_exit, record, settled,
                            state, exit_code, exit_reason, manifest, result, reason, stopped):
    q = tmp_path / "queue"
    ports.files.ensure_folder(q)
    record_path = tmp_path / "record.json"
    job = {"ticket": "T", "kind": kind, "class": "dev", "state": "running", "key": "one zone/tests",
           "command": ["swift", "test"], "submitted": 0, "started": 0, "tool": "swift",
           "env": {}, "pid": 999999, "record": str(record_path), "exit": None, "exit_reason": None}
    if manifest is not None:
        manifest_path = tmp_path / "team.toml"
        jin = "jin = 2\n" if manifest == ["jin.toml"] else ""
        ports.files.write_atomic(manifest_path, f"[land]\n{jin}root_files = {json.dumps(manifest)}\n")
        job["env"] = {env_name("CODETEAM_MANIFEST"): str(manifest_path)}
    if stopped is not None:
        job.update(stopped=stopped, reason=reason)
    ports.files.write_atomic(q / "T.json", json.dumps(job))
    if record is not None:
        ports.files.write_atomic(record_path, json.dumps(record))
    runner = Runner(ports, q, tmp_path / "queue.toml")
    runner.jobs = {j["ticket"]: j for j in runner.queue.all()}
    if child_exit is not None:
        runner.children["T"] = child(ports.proc, child_exit)
    if settled:
        job.update(state="done", exit=0, exit_reason=None)
        ports.files.write_atomic(q / "T.json", json.dumps(job))
    monkeypatch.setattr(ports.proc, "pid_alive", lambda pid, started=None: False)

    runner.reconcile()

    saved = runner.queue.read("T")
    if manifest == ["jin.toml"]:
        assert not ports.files.exists(runner.history.path) or not ports.files.read_text(runner.history.path).splitlines()
    assert (saved["state"], saved["exit"]) == (state, exit_code)
    if result is not None:
        assert saved["result"] == result
    if reason is not None:
        assert saved["reason"] == reason
    if exit_reason == "adopted":
        assert "adopted" in saved["exit_reason"]
    else:
        assert saved.get("exit_reason") == exit_reason


@pytest.mark.parametrize("submitter, expected_state, reason", [
    pytest.param("gone", "broken", "submitter gone before start", id="run-submitter-gone"),
    pytest.param("alive", "queued", None, id="run-submitter-alive"),
    pytest.param("reused", "broken", "submitter gone before start", id="run-submitter-reused"),
    pytest.param("absent", "queued", None, id="run-submitter-absent"),
])
def test_tick_queued_run_submitter(world, runner, ports, submitter, expected_state, reason):
    ports.env[env_name("CODETEAM_BUILD_BUDGET")] = "1"
    runner.start(world.put("blocker", cost=1))
    fields = {}
    if submitter != "absent":
        fields["submitter"] = child(ports.proc, 0, duration=0 if submitter == "gone" else 60)
    if submitter == "reused":
        fields["submitted"] = ports.clock.now() - 10
    world.put("T", **fields)
    runner.tick()
    saved = world.read("T")
    assert saved["state"] == expected_state
    assert saved["reason"] == reason


@pytest.mark.parametrize("kind, initial_state, fallback, submitted, expected_state, expected_starts, reason", [
    pytest.param("run", "running", False, 10.5, "broken", [101.5], "process gone without a fresh record", id="adopted-reused"),
    pytest.param("run", "running", True, 10.5, "running", [None], None, id="fallback-running"),
    pytest.param("slot", "queued", False, 10.5, "broken", [10.5], "submitter gone before start", id="submitter-reused"),
    pytest.param("slot", "running", False, 10.5, "done", [10.5], None, id="running-slot-reused"),
    pytest.param("slot", "queued", False, None, "broken", [], "submitter gone before start", id="submitter-no-stamp"),
])
def test_reconcile_reused_pid(ports, monkeypatch, tmp_path, kind, initial_state, fallback, submitted,
                              expected_state, expected_starts, reason):
    q = tmp_path / "queue"
    ports.files.ensure_folder(q)
    job = {"ticket": "T", "kind": kind, "class": "dev", "state": initial_state, "key": "one zone/tests",
           "command": ["swift", "test"], "started": 100.5, "tool": "swift",
           "env": {}, "pid": 999999, "record": None, "fallback": fallback}
    if submitted is not None:
        job["submitted"] = submitted
    ports.files.write_atomic(q / "T.json", json.dumps(job))
    runner = Runner(ports, q, tmp_path / "queue.toml")
    runner.jobs = {"T": job}
    starts = []

    def alive(pid, started=None):
        starts.append(started)
        return started is None

    monkeypatch.setattr(ports.proc, "pid_alive", alive)
    monkeypatch.setattr(runner_reconcile, "ps_command", lambda proc, pid: "swift test")
    monkeypatch.setattr(ports.rules, "tree_cpu", lambda *args, **kwargs: {})
    runner.reconcile()
    saved = runner.queue.read("T")
    assert saved["state"] == expected_state
    assert starts == expected_starts
    if reason is not None:
        assert saved["reason"] == reason
    if expected_state != "running":
        assert saved["exit"] == "unknown"
    if kind == "run" and not fallback:
        assert "adopted" in saved["exit_reason"]
    if kind == "slot" and initial_state == "running":
        assert "reused" in saved["exit_reason"]
