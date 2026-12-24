# codechi:test zit
"""Check a zone client's view of the records exchanged with the queue."""
import json
import signal
from pathlib import Path
from functools import partial

import pytest
from dan.buildq.slot.client import command
from dan.buildq.slot.record_exit import record_exit
from dan.testing.buildq import child, locked
from dan.testing.zone import fake_ports
from dan.zone.ports import Ports
from dan.zone.wait_job import wait_job


@pytest.fixture
def client(world):
    from dan.program.zone_rules import ZoneRules

    p = fake_ports(world.ports.root, {}, ZoneRules, Ports, shared=world.ports)
    p.files.ensure_folder(p.cwd / ".git")
    return p


@pytest.fixture
def zone(world, client):
    with locked(world.files, world.q / ".runner.lock"):
        yield partial(wait_job, ports=client)


def test_wait_and_orphaned_submit(world, runner, ports, zone, capsys):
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


def test_cached_submit_matches_direct(world, client, capsys):
    from dan.zone.cmd_job_submit import cmd_job_submit
    from dan.zone.cmd_test_run import cmd_test
    from dan.zone.record_hit import record_hit
    from dan.zone.record_path import record_path

    key = "e2e-two"
    _, _, digest, _, _ = record_hit(client.cwd, key, "", None, ports=client)
    hit = {"result": "PASS", "time": "2026-12-13T12:00:00", "hash": digest, "exit": 0}
    world.files.write_text(record_path(client.cwd, key), json.dumps(hit))
    args = ["--cached", "--key", key, "--", "sh", "-c", "echo survived"]
    before = world.files.list_folder(world.q)
    assert cmd_job_submit(args, ports=client) == 0
    cached = capsys.readouterr().out
    assert cmd_test(args, ports=client) == 0
    assert "already recorded" in cached and cached == capsys.readouterr().out
    assert world.files.list_folder(world.q) == before


def test_slot_wait_and_inside_job(world, runner, ports, zone, capsys):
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
    ports.pid = child(ports.proc, 0, 60)
    ports.proc.processes[ports.pid].parent = world.read("outer")["pid"]
    before = world.files.glob(world.q, "*.json")
    assert command(ports, "cargo", ["build"]) == [str(tool), "build"]
    assert ports.env["CODETEAM_BUILDQ_TICKET"] == "outer"
    assert world.files.glob(world.q, "*.json") == before
    world.finish("outer")
    runner.tick()
    assert zone(world.q, "outer", 0)[0] == 0

    manifest = world.q.parent / "jin-team.toml"
    world.files.write_text(manifest, '[land]\njin = 2\nroot_files = ["jin.toml"]\n')
    world.put("proof", jin2=True, worktree=str(ports.cwd), env={"CODETEAM_MANIFEST": str(manifest)})
    runner.tick()
    proof = world.read("proof")
    assert proof["state"] == "running" and proof["jin2"] is True
    process = ports.proc.processes[proof["pid"]]
    process.ends = ports.clock.monotonic() + 60
    ports.pid = child(ports.proc, 0, 60)
    ports.proc.processes[ports.pid].parent = proof["pid"]
    ports.env = process.invocation.env.copy()
    ports.env.update(ZONE_CCJIN="/tools/ccjin", CODETEAM_QUEUE_DIR=str(world.q), CODETEAM_BUILDQ_STALE="0")
    ports.ticket_suffix = lambda: "nested-proof"
    before = world.files.glob(world.q, "*.json")
    args = ["prove", "--level", "zut"]
    argv = command(ports, "ccjin", args)
    assert world.files.glob(world.q, "*.json") == before
    assert argv == ["/tools/ccjin", *args]
