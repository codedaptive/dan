import json
from types import SimpleNamespace

import pytest

from buildq.runner import runner_reconcile


@pytest.mark.parametrize(
    "kind, child_exit, record, settled, state, exit_code, exit_reason",
    [
        pytest.param("run", 0, {"result": "PASS", "exit": 0}, False, "done", 0, None, id="child-pass"),
        pytest.param("run", 3, {"result": "FAIL", "exit": 3}, False, "done", 3, None, id="child-fail"),
        pytest.param("run", -9, None, False, "broken", -9, "killed by SIGKILL", id="child-signal"),
        pytest.param("run", 2, None, False, "broken", 2, None, id="child-no-record"),
        pytest.param("run", None, None, False, "broken", "unknown", "adopted", id="adopted-no-record"),
        pytest.param("slot", None, None, True, "done", 0, None, id="slot-already-settled"),
    ],
)
def test_reconcile_job_exit(buildq, monkeypatch, tmp_path, kind, child_exit, record, settled,
                            state, exit_code, exit_reason):
    q = tmp_path / "queue"
    q.mkdir()
    record_path = tmp_path / "record.json"
    job = {"ticket": "T", "kind": kind, "class": "dev", "state": "running", "key": "one zone/tests",
           "command": ["swift", "test"], "submitted": 0, "started": 0, "tool": "swift",
           "env": {}, "pid": 999999, "record": str(record_path), "exit": None, "exit_reason": None}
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
    monkeypatch.setattr(runner_reconcile, "pid_alive", lambda pid: False)
    monkeypatch.setattr(runner_reconcile.codeteam_hang, "_process_table", lambda: {})

    runner.reconcile()

    saved = runner.queue.read("T")
    assert (saved["state"], saved["exit"]) == (state, exit_code)
    if exit_reason == "adopted":
        assert "adopted" in saved["exit_reason"]
    else:
        assert saved.get("exit_reason") == exit_reason
