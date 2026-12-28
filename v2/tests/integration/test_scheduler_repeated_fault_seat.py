# codechi:test zit
from pathlib import Path
from shlex import quote

import pytest

from dan.failures.parse_fault_line import parse_fault_line
from dan.model.process import Result
from dan.paths.fault_log import fault_log_path
from dan.scheduler.seat_turn import seat_turn
from dan.testing.scheduler_codex import seat_harness_stand_in


@pytest.mark.parametrize("reason,fail_append", [
    pytest.param("codex-trust-prompt", False, id="trust-repeat"),
    pytest.param("codex-agents-unchecked", False, id="agents-repeat"),
    pytest.param("codex-queue-failed", False, id="queue-repeat"),
    pytest.param("codex-home-refused", False, id="home-repeat"),
    pytest.param("codex-trust-prompt", True, id="trust-append-fails"),
    pytest.param("codex-agents-unchecked", True, id="agents-append-fails"),
    pytest.param("codex-queue-failed", True, id="queue-append-fails"),
    pytest.param("codex-home-refused", True, id="home-append-fails"),
])
def test_seat_repeated_fault_note(team_zit_scenario, tmp_path, rollout_stand_in, fail_fault_append, fault_notes,
                                  reason, fail_append):
    team, herdr, store, rt = team_zit_scenario
    team.t.m["seats"] = {"orchestrator": "Test Orchestrator"}
    team.t.m["lanes"] = [{"name": "a", "harness": "codex"}]
    rt.seat_harness = seat_harness_stand_in({"a": "codex"})
    panes = Path(__file__).parent.parent / "fixtures" / "codex" / "panes"
    path = fault_log_path(rt.ports.child_env()["HOME"])
    failed = []
    home = tmp_path / "codex-home"
    launch = team.dir / "launch" / "a.sh"
    rt.files.ensure_folder(launch.parent)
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
        if episode and fail_append:
            failed = fail_fault_append(rt, path)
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
        assert [record.reason for record in records] == [reason] * (1 if fail_append else episode + 1)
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
            f"fault {reason} seen twice within 60 minutes, in {team.session('a').cwd} and {team.session('a').cwd}; "
            "owner Dan"
        )
