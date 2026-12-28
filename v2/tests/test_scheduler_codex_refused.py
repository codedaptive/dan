# codechi:test zit
from pathlib import Path

import pytest

from dan.failures.parse_fault_line import parse_fault_line
from dan.paths.fault_log import fault_log_path
from dan.scheduler.codex_plugin_root import codex_plugin_root
from dan.scheduler.seat_turn import seat_turn


@pytest.mark.parametrize("function,record", [
    pytest.param(seat_turn, {"sid": "01a2a4b0-a168-7641-93fe-78e8b4a3e35d"}, id="seat-turn"),
    pytest.param(codex_plugin_root, {}, id="plugin-root"),
])
@pytest.mark.parametrize("clear", [False, True], ids=["once", "clear-then-refuse"])
def test_codex_home_refusal_fault(scenario, rollout_stand_in, function, record, clear):
    team, _, _, rt = scenario
    team.data.manifest["lanes"] = [{"name": "a", "harness": "codex"}]
    session, rec = team.session("a"), record.copy()
    home = Path(rt.ports.child_env()["HOME"]) / ".codex"
    rollout_stand_in(home, "rollout-2026-12-23T14-56-08-01a2a4b0-a168-7641-93fe-78e8b4a3e35d.jsonl")
    rt.files.ensure_folder(home / "plugins/cache" / f"dan-{Path(team.manifest).stem}" / "ccdan/1.0.0")
    launch = team.dir / "launch" / "a.sh"
    rt.files.ensure_folder(launch.parent)
    rt.files.write_text(launch, "")
    assert function(rt, session, rec) is None
    assert function(rt, session, rec) is None
    log = fault_log_path(rt.ports.child_env()["HOME"])
    assert rt.files.exists(log)
    lines = rt.files.read_text(log).splitlines()
    assert len(lines) == 1
    fault = parse_fault_line(lines[0])
    assert fault is not None
    assert (fault.reason, fault.tool, fault.folder) == ("codex-home-refused", "codeteam2", str(session.cwd))
    if clear:
        rt.files.write_text(launch, f"export CODEX_HOME={home}\n")
        assert function(rt, session, rec) is not None
        rt.files.write_text(launch, "")
        assert function(rt, session, rec) is None
        lines = rt.files.read_text(log).splitlines()
        assert len(lines) == 2
        fault = parse_fault_line(lines[1])
        assert fault is not None
        assert (fault.reason, fault.tool, fault.folder) == ("codex-home-refused", "codeteam2", str(session.cwd))
