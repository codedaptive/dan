# codechi:test zit
from pathlib import Path
from shlex import quote

import pytest

from dan.failures.parse_fault_line import parse_fault_line
from dan.model.env_name import env_name
from dan.model.process import Result
from dan.paths.fault_log import fault_log_path
from dan.scheduler.seat_turn import seat_turn
from dan.testing.scheduler_codex import seat_harness_stand_in, thread_record_stand_in


@pytest.mark.parametrize("reason,failure", [
    pytest.param("codex-trust-prompt", "none", id="trust-repeat"),
    pytest.param("codex-agents-unchecked", "none", id="agents-repeat"),
    pytest.param("codex-queue-failed", "none", id="queue-repeat"),
    pytest.param("codex-home-refused", "none", id="home-repeat"),
    pytest.param("codex-trust-prompt", "append", id="trust-append-fails"),
    pytest.param("codex-agents-unchecked", "append", id="agents-append-fails"),
    pytest.param("codex-queue-failed", "append", id="queue-append-fails"),
    pytest.param("codex-home-refused", "append", id="home-append-fails"),
    pytest.param("codex-trust-prompt", "lock", id="trust-lock-held"),
    pytest.param("codex-trust-prompt", "repeat-oserror", id="trust-repeat-oserror"),
    pytest.param("codex-trust-prompt", "repeat-runtimeerror", id="trust-repeat-runtimeerror"),
])
def test_seat_repeated_fault_note(team_zit_scenario, tmp_path, rollout_stand_in, fail_fault_append, hold_fault_lock,
                                  fault_notes, fail_fault_note, reason, failure):
    team, herdr, store, rt = team_zit_scenario
    team.t.m["seats"] = {"orchestrator": "Test Orchestrator"}
    team.t.m["lanes"] = [{"name": "a", "harness": "codex"}]
    rt.seat_harness = seat_harness_stand_in({"a": "codex"})
    panes = Path(__file__).parent.parent / "fixtures" / "codex" / "panes"
    path = fault_log_path(rt.ports.child_env()["HOME"])
    failed, attempts = [], []
    home = tmp_path / "codex-home"
    launch = team.dir / "launch" / "a.sh"
    rt.files.ensure_folder(launch.parent)
    if reason == "codex-queue-failed":
        swt = tmp_path / "seat" / "worktree"
        rt.files.ensure_folder(swt.parent / "ledger")
        rt.files.write(swt.parent / "ledger" / "ctx-state.thread.json", thread_record_stand_in("T"))
        rt.files.write(launch, f"export CODEX_HOME={quote(str(home))}\n"
                               f"export {env_name('CODETEAM_SWT')}={quote(str(swt))}\n")
    else:
        rt.files.write(launch, f"export CODEX_HOME={quote(str(home))}\n")
    if reason == "codex-home-refused":
        rollout = "rollout-2026-12-23T14-56-08-01a2a4b0-a168-7641-93fe-78e8b4a3e35d.jsonl"
        rollout_stand_in(home, rollout)
        team.state["a"]["sid"] = "01a2a4b0-a168-7641-93fe-78e8b4a3e35d"

    rt.ports.proc.programs["/opt/codex/bin/codex"] = lambda request: (0, Result(1))
    for episode in range(2):
        if reason == "codex-home-refused":
            if episode:
                rt.files.write(launch, f"export CODEX_HOME={quote(str(home))}\n")
                assert seat_turn(rt, team.session("a"), team.state["a"]) is not None
            rt.files.write(launch, "")
        if episode and failure == "append":
            failed = fail_fault_append(rt, path)
        elif episode and failure == "lock":
            attempts = hold_fault_lock(rt, path)
        elif episode and failure.startswith("repeat-"):
            error = OSError("mail store locked") if failure == "repeat-oserror" else RuntimeError("mail store broken")
            fail_fault_note(store, error)
        if reason == "codex-trust-prompt":
            if episode:
                herdr.screen = (panes / "idle-after-turn.txt").read_text()
                rt.screen_hold(team.session("a"), team.state)
            herdr.screen = (panes / "hook-trust-prompt.txt").read_text()
            rt.screen_hold(team.session("a"), team.state)
        elif reason == "codex-agents-unchecked":
            team.state["a"].update(starting_at=rt.clock.now() - episode - 1, first_turn_seen=True)
            rt.tick()
        elif reason == "codex-home-refused":
            assert seat_turn(rt, team.session("a"), team.state["a"]) is None
            assert seat_turn(rt, team.session("a"), team.state["a"]) is None
        else:
            herdr.screen = (panes / "idle-after-turn.txt").read_text()
            mid = store.add("general", "sender", "REQUEST", "Coord-a", "a", "Check this record")
            rt.deliver(team.session("a"), mid, team.state)
        records = [parse_fault_line(line) for line in rt.files.read_text(path).splitlines()]
        assert [record.reason for record in records if record.reason != "lock-wait"] == (
            [reason, reason] if episode and failure != "append" else [reason]
        )
        assert sum(record.reason == "lock-wait" for record in records) == (1 if episode and failure == "lock" else 0)
    assert len(failed) == (1 if failure == "append" else 0)
    if failure == "lock":
        assert attempts
        assert any(call.args[0].startswith(f"{team.session('a').display}: recorded {reason} fault unlocked")
                   for call in rt.log.call_args_list)
    elif failure == "append":
        assert any(call.args[0].endswith(f": could not record {reason} fault: fault log unavailable")
                   for call in rt.log.call_args_list)
    elif failure.startswith("repeat-"):
        assert any(call.args[0].startswith(f"{team.session('a').display}: recorded {reason} fault; "
                                           f"repeat check failed: {error}") for call in rt.log.call_args_list)
    notes = fault_notes(store)
    if failure != "none":
        assert notes == []
    else:
        assert len(notes) == 1
        assert (notes[0]["sender"], notes[0]["target"], notes[0]["recipient"]) == (
            "ccdan", "orc", "Test Orchestrator"
        )
        assert notes[0]["body"] == (
            f"fault {reason} seen twice within 60 minutes, in {team.session('a').cwd} and {team.session('a').cwd}; "
            "owner Dan"
        )
