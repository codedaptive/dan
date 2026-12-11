"""Unit tests for the watchdog's queue sweep (sweep_queue): a zone-tool that fails to cancel a dead queued job is
logged with its exit code and the last line of its stderr, and the sweep goes on to cancel the next job. The queue is a
temp folder and zone-tool a fake: nothing here touches a real queue."""

import json
from pathlib import Path
import re
import runpy
from unittest.mock import patch

import pytest


SETUP = runpy.run_path(str(Path(__file__).with_name("conftest.py")))


@pytest.mark.parametrize(
    "failed, cancelled, stderr",
    [("ticket-a", "ticket-b", "Traceback (most recent call last):\n  import failed\n"
      "ModuleNotFoundError: No module named 'codeteam_jj_file_list'\n")],
    ids=["cancel-fails-then-next-job-is-cancelled"],
)
def test_sweep_queue_logs_failed_cancel_and_continues(tmp_path, capsys, failed, cancelled, stderr):
    watchdog, _ = SETUP["load_watchdog"]()
    sweep = SETUP["module"]("sweep_queue")
    for name in ("first.json", "second.json"):
        (tmp_path / name).touch()
    for path, ticket in zip(tmp_path.glob("*.json"), (failed, cancelled)):
        path.write_text(json.dumps({
            "kind": "slot", "state": "queued", "ticket": ticket, "pid": 123,
            "command": ["build"], "worktree": "/scratch/tree",
        }))

    calls = []

    def fake_run(argv, **kwargs):
        calls.append(argv)
        return {
            failed: SETUP["done"](1, stderr=stderr),
            cancelled: SETUP["done"](0, stdout=f"{cancelled}: cancelled\n"),
        }[argv[-1]]

    with (patch.object(sweep, "pid_alive", return_value=False),
          patch.object(sweep, "notify"), patch("subprocess.run", side_effect=fake_run)):
        lines = watchdog.sweep_queue(tmp_path)

    assert [argv[-1] for argv in calls] == [failed, cancelled]
    assert lines == [f"cancelled {cancelled}: queued build whose process is gone (/scratch/tree)"]
    logged = [line for line in capsys.readouterr().out.splitlines() if failed in line]
    assert len(logged) == 1
    assert re.match(r"^\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2} queue: ", logged[0])
    assert "exit 1" in logged[0]
    assert "ModuleNotFoundError: No module named 'codeteam_jj_file_list'" in logged[0]
