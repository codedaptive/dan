# codechi:test zit
import json

import pytest

from dan.buildq.runner.runner import Runner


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
                  env={"CODETEAM_MANIFEST": str(manifest), "PATH": "/team"}, log_offset=offset)

    Runner(ports, world.q, world.conf).tick()
    settled = world.read(ticket)
    assert (settled["state"], settled["reason"], settled["exit"]) == ("broken", reason, "unknown")
    assert "result_ids" not in settled
