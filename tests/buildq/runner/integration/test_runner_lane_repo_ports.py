# codechi:test zit
import json

import pytest
from dan.buildq.runner.main import main
from dan.buildq.runner.read_swap import read_swap
from dan.buildq.runner.runner import Runner
from dan.model.process import Result
from dan.paths.env_name import env_name


@pytest.mark.parametrize("home_value", ["queue", "config", "named"])
def test_main_expands_home_paths(ports, tmp_path, monkeypatch, home_value):
    monkeypatch.setitem(ports.env, "HOME", str(tmp_path))
    monkeypatch.setitem(ports.env, "CODETEAM_QUEUE_DIR", "~/q" if home_value == "queue" else str(tmp_path / "q"))
    monkeypatch.setitem(ports.env, env_name("CODETEAM_QUEUE_CONF"), "~/c.toml" if home_value == "config" else str(tmp_path / "c.toml"))
    if home_value == "named":
        ports.env.update({"CODETEAM_QUEUE_DIR": "~builder/q",
                          env_name("CODETEAM_QUEUE_CONF"): "~builder/c.toml"})
    ports.files.write_atomic(tmp_path / "c.toml", "budget = 37\n")
    ports.files.write_atomic(tmp_path / "load", "0 0.0")
    monkeypatch.setitem(ports.env, env_name("CODETEAM_BUILDQ_LOAD_FILE"), str(tmp_path / "load"))
    assert main(ports, ["--once"]) == 0
    q = tmp_path / "q"
    assert (ports.files.exists(q) and ports.files.info(q).is_dir)
    assert ports.files.info(q).mode & 0o777 == 0o700
    assert json.loads(ports.files.read_text(tmp_path / "queue-runner.json"))["budget"] == 37


@pytest.mark.parametrize("value,contents,expected", [("~/load", "0 0.25", 0.25)], ids=["home"])
def test_read_swap_expands_home(ports, tmp_path, monkeypatch, value, contents, expected):
    monkeypatch.setitem(ports.env, "HOME", str(tmp_path))
    monkeypatch.setitem(ports.env, env_name("CODETEAM_BUILDQ_LOAD_FILE"), value)
    ports.files.write_atomic(tmp_path / "load", contents)
    assert read_swap(ports) == expected


@pytest.mark.parametrize(
    ("second_key", "expected_states"),
    [
        pytest.param("repo tests/integration test-group=integration", ["running", "running"], id="lane-and-repo"),
        pytest.param("lane other", ["queued", "running"], id="two-lanes"),
    ],
)
def test_tick_lane_and_repo_ports(ports, tmp_path, second_key, expected_states):
    q = tmp_path / "queue"
    tree = tmp_path / "worktree"
    ports.files.ensure_folder(tree / "tests/integration")
    ports.files.ensure_folder(q)
    ports.files.write_atomic(tmp_path / "queue.toml", "budget = 6\n")
    for index, key in enumerate(("lane runtime", second_key)):
        ticket = f"job-{index}"
        job = {"ticket": ticket, "kind": "run", "class": "pre", "state": "queued", "key": key,
               "command": [ticket], "submitted": index + 1, "tool": "tool", "env": {},
               "record": str(tmp_path / f"{ticket}.record"), "worktree": str(tree)}
        ports.files.write_atomic(q / f"{ticket}.json", json.dumps(job))
    ports.proc.programs["tool"] = lambda call: (60, Result(0))
    runner = Runner(ports, q, tmp_path / "queue.toml")
    runner.tick()
    states = {t: runner.queue.read(t)["state"] for t in ("job-0", "job-1")}
    assert sorted(states.values()) == expected_states
    assert {t for t in states if states[t] == "running"} == set(runner.children)
    for ticket, pid in runner.children.items():
        process = ports.proc.processes[pid]
        assert process.invocation.argv == ("tool", "test", "--", ticket)
        assert ports.proc.pid_alive(pid)
