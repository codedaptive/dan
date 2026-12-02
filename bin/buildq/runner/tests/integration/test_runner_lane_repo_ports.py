import json
import time

import pytest


@pytest.mark.parametrize("home_value", ["queue", "config"])
def test_main_expands_home_paths(buildq, tmp_path, monkeypatch, home_value):
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("CODETEAM_QUEUE_DIR", "~/q" if home_value == "queue" else str(tmp_path / "q"))
    monkeypatch.setenv("CODETEAM_QUEUE_CONF", "~/c.toml" if home_value == "config" else str(tmp_path / "c.toml"))
    (tmp_path / "c.toml").write_text("budget = 37\n")
    (tmp_path / "load").write_text("0 0.0")
    monkeypatch.setenv("CODETEAM_BUILDQ_LOAD_FILE", str(tmp_path / "load"))
    assert buildq.main(["--once"]) == 0
    q = tmp_path / "q"
    assert q.is_dir()
    assert q.stat().st_mode & 0o777 == 0o700
    assert json.loads((tmp_path / "queue-runner.json").read_text())["budget"] == 37


@pytest.mark.parametrize("value,contents,expected", [("~/load", "0 0.25", 0.25)], ids=["home"])
def test_read_swap_expands_home(buildq, tmp_path, monkeypatch, value, contents, expected):
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("CODETEAM_BUILDQ_LOAD_FILE", value)
    (tmp_path / "load").write_text(contents)
    assert buildq.read_swap() == expected


@pytest.mark.parametrize(
    ("second_key", "expected_states"),
    [
        pytest.param("repo tests/integration test-group=integration", ["running", "running"], id="lane-and-repo"),
        pytest.param("lane other", ["queued", "running"], id="two-lanes"),
    ],
)
def test_tick_lane_and_repo_ports(buildq, tmp_path, lane_jobs, second_key, expected_states):
    q, conf, release = lane_jobs(second_key)
    runner = buildq.Runner(q, conf)
    try:
        runner.tick()
        states = {ticket: json.loads((q / f"{ticket}.json").read_text())["state"]
                  for ticket in ("job-0", "job-1")}
        assert sorted(states.values()) == expected_states
        started = [tmp_path / f"{ticket}.started" for ticket, state in states.items() if state == "running"]
        while not all(marker.exists() for marker in started):
            time.sleep(0.05)
        assert not any((tmp_path / f"{ticket}.finished").exists() for ticket in states)
    finally:
        release.touch()
        for child in runner.children.values():
            child.wait()
