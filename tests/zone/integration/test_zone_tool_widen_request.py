# codechi:test zit
import json

import pytest
from dan.paths.env_name import env_name
from dan.zone.cmd_check import cmd_check
from dan.zone.cmd_job_submit import cmd_job_submit
from dan.zone.constants import REFUSED


@pytest.fixture
def calls(zone_ports, patch_zt, tmp_path):
    zone_ports.env = {env_name("CODETEAM_MANIFEST"): "/virtual/team.toml"}
    events = []
    patch_zt("widen_request", lambda root, env: events.append(("widen", root, env)))
    patch_zt("snapshot", lambda root: events.append(("snapshot", root)) or "snapshot")
    patch_zt("code_hash", lambda root, scope, snap: events.append(("hash", root)) or "hash")
    return events


def test_check_widens_before_snapshot_and_hash(zone_ports, calls, patch_zt, tmp_path):
    patch_zt("_guards_load_strict", lambda root: {})
    patch_zt("guards_write_back", lambda root, guards: None)
    patch_zt("run_check", lambda *args, **kwargs: (True, [], "test"))
    assert cmd_check(["zone"], ports=zone_ports) == 0
    assert calls == [("widen", tmp_path, zone_ports.env), ("snapshot", tmp_path), ("hash", tmp_path)]
    assert calls[0][2] is zone_ports.env


@pytest.mark.parametrize("cached", [False, True], ids=["snapshot", "record-hit"])
def test_job_submit_widens_before_snapshot_or_record_hit(zone_ports, calls, patch_zt, tmp_path, cached):
    patch_zt("guard_run", lambda *args: "refused")

    def record_hit(root, *args):
        calls.append(("record_hit", root))
        return None, None, "hash", None, None

    patch_zt("record_hit", record_hit)
    args = (["--cached"] if cached else []) + ["--", "test-command"]
    assert cmd_job_submit(args, ports=zone_ports) == REFUSED
    expected = [("widen", tmp_path, zone_ports.env)]
    expected += [("record_hit", tmp_path)] if cached else [("snapshot", tmp_path), ("hash", tmp_path)]
    assert calls == expected
    assert calls[0][2] is zone_ports.env


def test_running_job_goes_directly_to_cmd_test_without_widening(zone_ports, live_zone_pid, calls, patch_zt):
    zone_ports.files.ensure_folder(zone_ports.queue)
    zone_ports.files.write_atomic(zone_ports.queue / "ticket.json", json.dumps(
        {"ticket": "ticket", "state": "running", "pid": 42, "fallback": True, "pid_stamp": zone_ports.clock.now()}))
    zone_ports.env[env_name("CODETEAM_BUILDQ_TICKET")] = "ticket"
    forwarded = []
    patch_zt("cmd_test", lambda args: forwarded.append(args) or 17)
    assert cmd_job_submit(["--", "test-command"], ports=zone_ports) == 17
    assert forwarded == [["--", "test-command"]]
    assert calls == []
