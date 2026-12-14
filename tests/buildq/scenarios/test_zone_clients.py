"""Check a zone client's view of the records exchanged with the queue."""
import json
import signal
from pathlib import Path
from types import SimpleNamespace

import pytest
from dan.buildq.slot.client import command
from dan.buildq.slot.record_exit import record_exit
from dan.testing.buildq import child


@pytest.fixture
def zone(world, monkeypatch):
    monkeypatch.syspath_prepend(str(Path(__file__).resolve().parents[3] / "zone"))
    from zone_tool import print_done, print_waiting, wait_job
    clock = world.ports.clock
    monkeypatch.setattr(wait_job, "time", SimpleNamespace(time=clock.now))
    monkeypatch.setattr(wait_job, "env_seconds", lambda key, default: default)
    monkeypatch.setattr(wait_job, "read_job", lambda q, ticket: world.read(ticket))
    monkeypatch.setattr(wait_job, "beat_age", lambda q: clock.now() - json.loads(world.files.read_text(world.beat))["beat"])
    monkeypatch.setattr(wait_job, "runner_held", lambda q: True)
    monkeypatch.setattr(wait_job, "pause_until", lambda deadline: clock.sleep(min(1, deadline-clock.now())))
    monkeypatch.setattr(print_waiting, "read_jobs", lambda q: [world.read(p.stem) for p in world.files.glob(q, "*.json")])
    monkeypatch.setattr(print_done, "_read_record", lambda p: json.loads(world.files.read_text(p)) if p else {})
    def wait(q, ticket, limit):
        def log_text(path, **kw):
            if not world.files.exists(path):
                raise FileNotFoundError(path)
            return world.files.read_text(path, **kw)
        with monkeypatch.context() as local:
            local.setattr(Path, "read_text", log_text)
            return wait_job.wait_job(q, ticket, limit)
    return wait


def test_wait_and_orphaned_submit(world, runner, ports, zone, monkeypatch, capsys):
    ports.env["CODETEAM_BUILD_BUDGET"] = "1"
    world.put("first", env={"CODETEAM_SESSION": "s-e2e"})
    world.put("second")
    runner.tick()
    assert world.running() == ["first"]
    assert world.read("first")["env"]["CODETEAM_SESSION"] == "s-e2e"
    assert zone(world.q, "second", 1)[0] == 4
    assert "WAITING: queued" in capsys.readouterr().out
    world.finish("first")
    runner.tick()
    assert world.read("first")["state"] == "done" and world.read("first")["env"] == {}
    assert zone(world.q, "first", 0)[0] == 0
    capsys.readouterr()
    for ticket, output in (("second", "second"), ("third", "survived")):
        if ticket == "third":
            submitter = child(ports.proc, 0, 60)
            world.put(ticket)
            runner.tick()
            ports.proc.signal(submitter, signal.SIGKILL)
            assert ports.proc.pid_alive(world.read(ticket)["pid"])
        world.files.append(world.q / f"{ticket}.log", output)
        world.finish(ticket)
        runner.tick()
        assert zone(world.q, ticket, 0)[0] == 0
        text = capsys.readouterr().out
        assert output in text and "zone-test: PASS (exit 0); record " in text


def test_cached_submit_matches_direct(world, zone, monkeypatch, capsys):
    from zone_tool import answer_from_record, cmd_job_submit, cmd_test_run
    hit = {"result":"PASS", "time":"2026-12-13T12:00:00", "hash":"same", "exit":0}
    monkeypatch.setattr(answer_from_record, "commit_state", lambda root: (None, True))
    monkeypatch.setattr(answer_from_record, "test_group", lambda: "unit")
    monkeypatch.setattr(cmd_job_submit, "widen_once", lambda *a: None)
    monkeypatch.setattr(cmd_job_submit, "queue_dir", lambda: pytest.fail("cached submit consulted the queue"))
    for mod in (cmd_job_submit, cmd_test_run):
        monkeypatch.setattr(mod, "top", lambda: world.q.parent)
        monkeypatch.setattr(mod, "_zone_dir", lambda: ".")
        monkeypatch.setattr(mod, "whole_set_refused", lambda *a: False)
        monkeypatch.setattr(mod, "jin_team", lambda env: False)
        monkeypatch.setattr(mod, "record_hit", lambda *a: (hit, None, "same", None, None))
        monkeypatch.setattr(mod, "os", SimpleNamespace(environ={}))
    args = ["--cached", "--key", "e2e-two", "--", "sh", "-c", "echo survived"]
    before = world.files.list_folder(world.q)
    assert cmd_job_submit.cmd_job_submit(args) == 0
    cached = capsys.readouterr().out
    assert cmd_test_run.cmd_test(args) == 0
    assert cached and cached == capsys.readouterr().out
    assert world.files.list_folder(world.q) == before


def test_slot_wait_and_inside_job(world, runner, ports, zone, capsys, monkeypatch):
    tool = ports.home / "cargo"
    world.files.write_atomic(tool, "cargo", mode=0o700)
    ports.env.update(PATH=str(ports.home))
    argv = command(ports, "cargo", ["build"])
    assert argv[3:] == [str(tool), "build"] and ports.env["CODETEAM_SLOT_HELD"] == "1"
    path = Path(argv[2])
    row = world.read(path.stem)
    assert row["kind"] == "slot" and row["class"] == "dev"
    record_exit(ports, path, 0)
    assert zone(world.q, path.stem, 1)[0] == 0
    assert "(exit 0)" in capsys.readouterr().out
    world.put("outer", env={"PATH": str(ports.home)})
    runner.tick()
    ports.env = world.marks["outer"][0].env.copy()
    before = world.files.glob(world.q, "*.json")
    assert command(ports, "cargo", ["build"]) == [str(tool), "build"]
    assert ports.env["CODETEAM_BUILDQ_TICKET"] == "outer"
    assert world.files.glob(world.q, "*.json") == before
    world.finish("outer")
    runner.tick()
    assert zone(world.q, "outer", 0)[0] == 0
