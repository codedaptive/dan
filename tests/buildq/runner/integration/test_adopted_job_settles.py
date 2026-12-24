# codechi:test zit
import json

import pytest

from dan.buildq.runner.runner import Runner
from dan.paths.env_name import env_name


@pytest.mark.parametrize("ticket,reason", [
    pytest.param("A", "Jin's report gave exit 5; 7 tests remaining.", id="report-after-offset"),
    pytest.param("B", "ccjin prove gave no exit of its own (exit unknown).", id="report-before-offset-only"),
])
def test_adopted_job_settles(world, ports, ticket, reason):
    manifest = world.q.parent / "job.toml"
    ports.files.write_text(manifest, '[land]\njin = 2\nroot_files = ["jin.toml"]\n')
    for name, old_report, new_report in (
        ("A", {"exit": 3, "refusal": "old"}, {"exit": 5, "refusal": None, "remaining": 7}),
        ("B", {"exit": 4, "refusal": "not mine"}, None),
    ):
        log = world.q / f"{name}.log"
        ports.files.write_text(log, json.dumps(old_report) + "\n")
        offset = ports.files.info(log).size
        if new_report is not None:
            ports.files.append(log, json.dumps(new_report) + "\n")
        world.put(name, state="running", started=ports.clock.now(), pid=999, worktree="/tmp/shared-tree",
                  env={env_name("CODETEAM_MANIFEST"): str(manifest), "PATH": "/team"}, log_offset=offset)

    Runner(ports, world.q, world.conf).tick()
    settled = world.read(ticket)
    assert (settled["state"], settled["reason"], settled["exit"]) == ("broken", reason, "unknown")
    assert "result_ids" not in settled


@pytest.mark.parametrize("fresh,other,manifest,stale", [
    pytest.param("A", "B", False, False, id="no-manifest-missing"),
    pytest.param("B", "A", True, True, id="manifest-stale"),
])
def test_adopted_run_settles_from_own_record(world, ports, fresh, other, manifest, stale):
    env = {}
    if manifest:
        path = world.q.parent / "job.toml"
        ports.files.write_text(path, '[land]\nroot_files = ["queue.toml"]\n')
        env[env_name("CODETEAM_MANIFEST")] = str(path)

    for ticket in (fresh, other):
        record = world.q.parent / f"{ticket}.record"
        if ticket == other and stale:
            world.write(record, {"result": "FAIL", "exit": 1})
        world.put(ticket, state="running", started=ports.clock.now(), pid=999,
                  worktree="/tmp/shared-tree", env=env, record=str(record), record_mtime=ports.clock.now())

    ports.clock.sleep(1)
    world.write(world.q.parent / f"{fresh}.record", {"result": "PASS", "exit": 0})
    Runner(ports, world.q, world.conf).tick()

    settled = world.read(fresh)
    assert (settled["state"], settled["result"], settled["exit"]) == ("done", "PASS", 0)
    settled = world.read(other)
    assert (settled["state"], settled["reason"], settled["exit"]) == (
        "broken", "process gone without a fresh record", "unknown")
