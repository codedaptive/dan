# codechi:test zit
from pathlib import Path

import pytest

from dan.failures.parse_fault_line import parse_fault_line
from dan.paths.fault_log import fault_log_path
from dan.testing.scheduler_codex import seat_harness_stand_in


@pytest.mark.parametrize("failure,expected_reasons,expected_lock_wait", [
    pytest.param("none", 2, 0, id="restart-repeat"),
    pytest.param("append", 1, 0, id="restart-append-fails"),
    pytest.param("lock", 2, 1, id="restart-lock-held"),
    pytest.param("repeat-oserror", 2, 0, id="restart-repeat-oserror"),
    pytest.param("repeat-runtimeerror", 2, 0, id="restart-repeat-runtimeerror"),
])
def test_restart_repeated_fault_note(team_zit_scenario, fail_fault_append, hold_fault_lock, fault_notes, monkeypatch,
                                     failure, expected_reasons, expected_lock_wait):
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
    failed, attempts = [], []

    if failure == "append":
        failed = fail_fault_append(rt, path)
    elif failure == "lock":
        attempts = hold_fault_lock(rt, path)
    elif failure.startswith("repeat-"):
        add = store.add
        error = OSError("mail store locked") if failure == "repeat-oserror" else RuntimeError("mail store broken")

        def add_or_fail(channel, sender, kind, recipient, target, body, *args, **kwargs):
            if body.startswith("fault "):
                raise error
            return add(channel, sender, kind, recipient, target, body, *args, **kwargs)

        monkeypatch.setattr(store, "add", add_or_fail)
    herdr.screen = None
    herdr.completions["a"] = 4
    rt.tick()
    records = [parse_fault_line(line) for line in rt.files.read_text(path).splitlines()]
    assert sum(record.reason == reason for record in records) == expected_reasons
    assert sum(record.reason == "lock-wait" for record in records) == expected_lock_wait
    assert len(failed) == (1 if failure == "append" else 0)
    if failure == "lock":
        assert attempts
        assert any(call.args[0].startswith("a: recorded restart fault unlocked") for call in rt.log.call_args_list)
    elif failure == "append":
        assert any(call.args == ("a: could not record restart fault: fault log unavailable",)
                   for call in rt.log.call_args_list)
    elif failure.startswith("repeat-"):
        assert any(call.args[0].startswith(f"a: recorded restart fault; repeat check failed: {error}")
                   for call in rt.log.call_args_list)
    notes = fault_notes(store)
    if failure != "none":
        assert notes == []
    else:
        assert len(notes) == 1
        assert (notes[0]["sender"], notes[0]["target"], notes[0]["recipient"]) == (
            "ccdan", "orc", "Test Orchestrator"
        )
        assert notes[0]["body"] == (
            f"fault {reason} seen twice within 60 minutes, in {team.dir} and {team.dir}; owner Dan"
        )
