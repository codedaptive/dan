# codechi:test zit
from pathlib import Path

import pytest

from dan.failures.parse_fault_line import parse_fault_line
from dan.paths.fault_log import fault_log_path
from dan.testing.scheduler_codex import seat_harness_stand_in


@pytest.mark.parametrize("fail_append", [
    pytest.param(False, id="restart-repeat"),
    pytest.param(True, id="restart-append-fails"),
])
def test_restart_repeated_fault_note(team_zit_scenario, fail_fault_append, fault_notes, fail_append):
    team, herdr, store, rt = team_zit_scenario
    team.t.m["seats"] = {"orchestrator": "Test Orchestrator"}
    rt.seat_harness = seat_harness_stand_in({"a": "codex"})
    herdr.status["a"] = "working"
    herdr.screen = None
    herdr.completions["a"] = 1
    team.state["a"].update(
        restart_pending=True, restart_marked_at=rt.clock.now() - 3600,
        status="working", state_since=rt.clock.now() - 120, bg_until=rt.clock.now() + 600,
    )
    path = fault_log_path(rt.ports.child_env()["HOME"])
    reason = "a: restart past its deadline held because the screen is unreadable; no /exit sent"
    rt.tick()
    herdr.completions["a"] = 2
    rt.tick()
    records = [parse_fault_line(line) for line in rt.files.read_text(path).splitlines()]
    assert [record.reason for record in records] == [reason]
    assert not fault_notes(store)

    panes = Path(__file__).parent.parent / "fixtures" / "codex" / "panes"
    herdr.screen = (panes / "hook-trust-prompt.txt").read_text()
    herdr.completions["a"] = 3
    rt.tick()
    failed = []

    if fail_append:
        failed = fail_fault_append(rt, path)
    herdr.screen = None
    herdr.completions["a"] = 4
    rt.tick()
    records = [parse_fault_line(line) for line in rt.files.read_text(path).splitlines()]
    assert sum(record.reason == reason for record in records) == (1 if fail_append else 2)
    assert len(failed) == int(fail_append)
    notes = fault_notes(store)
    if fail_append:
        assert notes == []
    else:
        assert len(notes) == 1
        assert (notes[0]["sender"], notes[0]["target"], notes[0]["recipient"]) == (
            "ccdan", "orc", "Test Orchestrator"
        )
        assert notes[0]["body"] == (
            f"fault {reason} seen twice within 60 minutes, in {team.dir} and {team.dir}; owner Dan"
        )
