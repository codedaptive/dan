# codechi:test zit
import json

import pytest
from dan.fakes.proc import Invocation, Process
from dan.model.process import Result
from dan.zone.cmd_check import cmd_check
from dan.zone.cmd_job_submit import cmd_job_submit
from dan.zone.constants import REFUSED
from dan.zone.guard_run import guard_run
from dan.zone.widen_request import widen_request


@pytest.fixture
def calls(zone_ports, patch_zt, tmp_path):
    zone_ports.env = {"CODETEAM_MANIFEST": "/virtual/team.toml"}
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


@pytest.mark.parametrize("site", ["submit", "guard", "widen"])
@pytest.mark.parametrize("case,held", [
    pytest.param("build", True, id="live-build-ticket"),
    pytest.param("slot", True, id="live-slot-ticket"),
    pytest.param("stale", False, id="stale-ticket"),
    pytest.param("unrelated", False, id="unrelated-holder"),
    pytest.param("reused", False, id="reused-pid"),
    pytest.param("held-only", False, id="held-flag-only"),
    pytest.param("empty", False, id="empty-build-ticket"),
])
def test_only_held_tickets_skip_queue_guard_and_widen(runner, patch_zt, site, case, held):
    p = runner.p
    ticket = "allocation"
    holder = 900
    p.files.ensure_folder(p.queue)
    p.proc.processes[holder] = Process(Invocation(("holder",), "/", {}, b"", False),
                                        p.clock.now_ns() // 1000, 1, 1, p.clock.monotonic() + 100)
    p.read_table = lambda: {p.pid: (1 if case == "unrelated" else holder, 0.0), holder: (1, 0.0)}
    stamp = "submitted" if case == "slot" else "started"
    job = {"kind": "slot" if case == "slot" else "run", "state": "done" if case == "stale" else "running",
           "pid": holder, stamp: p.clock.now() - (10 if case == "reused" else 0)}
    p.files.write_atomic(p.queue / f"{ticket}.json", json.dumps(job))
    key = "CODETEAM_SLOT_TICKET" if case == "slot" else "CODETEAM_BUILDQ_TICKET"
    if case == "held-only":
        p.env["CODETEAM_SLOT_HELD"] = "1"
    else:
        p.env[key] = "" if case == "empty" else ticket
    manifest = p.root / "team.toml"
    p.files.write_atomic(manifest, '[land]\nhistory = "ccwuji"\n')
    p.env["CODETEAM_MANIFEST"] = str(manifest)
    if site == "submit":
        events = []
        patch_zt("cmd_test", lambda args: events.append("test") or 17)
        patch_zt("widen_request", lambda root, env: events.append("widen"))
        result = cmd_job_submit(["--", "true"], ports=p)
        assert result == (17 if held else 0)
        assert events == (["test"] if held else ["widen"])
        assert len(runner.jobs()) == (0 if held else 1)
    elif site == "guard":
        p.env.pop("ZONE_CHECK")
        p.env["ZONE_CHECK_CMD"] = "false"
        p.proc.programs["sh"] = lambda call: (0, Result(1, b"check failed"))
        result = guard_run(p.cwd, "one pkg", "tree", False, ports=p)
        assert (result is None) == held
        if not held:
            assert "REFUSED" in result
    else:
        land = []
        p.proc.programs[str(p.root / "bin/codeteam-land")] = lambda call: (land.append(call.argv) or 0, Result(0))
        widen_request(p.cwd, p.env, ports=p)
        assert len(land) == (0 if held else 1)
