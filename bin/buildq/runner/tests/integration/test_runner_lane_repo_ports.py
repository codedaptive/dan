import json
import os
import subprocess
import sys
import time

import pytest


@pytest.mark.parametrize(
    ("second_key", "expected_states"),
    [
        pytest.param("repo tests/integration test-group=integration", ["running", "running"], id="lane-and-repo"),
        pytest.param("lane other", ["queued", "running"], id="two-lanes"),
    ],
)
def test_tick_lane_and_repo_ports(buildq, tmp_path, monkeypatch, second_key, expected_states):
    q = tmp_path / "queue"
    q.mkdir()
    worktree = tmp_path / "worktree"
    (worktree / "tests" / "integration").mkdir(parents=True)
    conf = tmp_path / "queue.toml"
    conf.write_text("budget = 6\n")
    load = tmp_path / "load"
    load.write_text("x 0.0")
    monkeypatch.setenv("CODETEAM_BUILDQ_LOAD_FILE", str(load))
    release = tmp_path / "release"
    tool = tmp_path / "tool"
    tool.write_text(
        f"#!{sys.executable}\n"
        "import pathlib, sys, time\n"
        "started, release, finished = map(pathlib.Path, sys.argv[3:6])\n"
        "started.touch()\n"
        "while not release.exists():\n"
        "    time.sleep(0.05)\n"
        "finished.touch()\n"
    )
    tool.chmod(0o755)
    for index, key in enumerate(("lane runtime", second_key)):
        ticket = f"job-{index}"
        job = {
            "ticket": ticket, "kind": "run", "class": "pre", "state": "queued", "key": key,
            "command": [str(tmp_path / f"{ticket}.started"), str(release), str(tmp_path / f"{ticket}.finished")],
            "submitted": index + 1, "tool": str(tool), "env": {"PATH": os.environ.get("PATH", "")},
            "record": str(tmp_path / f"{ticket}.record"), "worktree": str(worktree),
        }
        (q / f"{ticket}.json").write_text(json.dumps(job))
    runner = buildq.Runner(q, conf)
    try:
        runner.tick()
        states = {ticket: json.loads((q / f"{ticket}.json").read_text())["state"]
                  for ticket in ("job-0", "job-1")}
        assert sorted(states.values()) == expected_states
        started = [tmp_path / f"{ticket}.started" for ticket, state in states.items() if state == "running"]
        deadline = time.monotonic() + 30
        while not all(marker.exists() for marker in started) and time.monotonic() < deadline:
            time.sleep(0.05)
        assert all(marker.exists() for marker in started)
        assert not any((tmp_path / f"{ticket}.finished").exists() for ticket in states)
    finally:
        release.touch()
        for child in runner.children.values():
            try:
                child.wait(timeout=10)
            except subprocess.TimeoutExpired:
                child.kill()
                child.wait()
