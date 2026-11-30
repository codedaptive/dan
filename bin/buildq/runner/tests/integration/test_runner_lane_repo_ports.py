import json
import time

import pytest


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
