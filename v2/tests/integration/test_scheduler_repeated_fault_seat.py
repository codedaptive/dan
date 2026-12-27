# codechi:test zit
from pathlib import Path

import pytest

from dan.failures.parse_fault_line import parse_fault_line
from dan.model.process import Result
from dan.paths.fault_log import fault_log_path
from dan.testing.scheduler_codex import seat_harness_stand_in


@pytest.fixture
def tmp_path(tmp_path):
    folder = tmp_path / "team-zit"
    folder.mkdir()
    return folder


@pytest.mark.parametrize("reason,fail_append", [
    pytest.param("codex-trust-prompt", False, id="trust-repeat"),
    pytest.param("codex-agents-unchecked", False, id="agents-repeat"),
    pytest.param("codex-queue-failed", False, id="queue-repeat"),
    pytest.param("codex-trust-prompt", True, id="trust-append-fails"),
    pytest.param("codex-agents-unchecked", True, id="agents-append-fails"),
    pytest.param("codex-queue-failed", True, id="queue-append-fails"),
])
def test_seat_repeated_fault_note(scenario, monkeypatch, reason, fail_append):
    team, herdr, store, rt = scenario
    team.t.m["seats"] = {"orchestrator": "Test Orchestrator"}
    team.t.m["lanes"] = [{"name": "a", "harness": "codex"}]
    rt.seat_harness = seat_harness_stand_in({"a": "codex"})
    panes = Path(__file__).parent.parent / "fixtures" / "codex" / "panes"
    path = fault_log_path(rt.ports.child_env()["HOME"])
    append = rt.files.append
    failed = []

    def append_or_fail(target, data, **kwargs):
        if Path(target) == path:
            failed.append(target)
            raise OSError("fault log unavailable")
        return append(target, data, **kwargs)

    rt.ports.proc.programs["/opt/codex/bin/codex"] = lambda request: (0, Result(1))
    for episode in range(2):
        if episode and fail_append:
            monkeypatch.setattr(rt.files, "append", append_or_fail)
        if reason == "codex-trust-prompt":
            if episode:
                herdr.screen = (panes / "idle-after-turn.txt").read_text()
                rt.screen_hold(team.session("a"), team.state)
            herdr.screen = (panes / "hook-trust-prompt.txt").read_text()
            rt.screen_hold(team.session("a"), team.state)
        elif reason == "codex-agents-unchecked":
            team.state["a"].update(starting_at=rt.clock.now() - episode - 1, first_turn_seen=True)
            rt.tick()
        else:
            herdr.screen = (panes / "idle-after-turn.txt").read_text()
            mid = store.add("general", "sender", "REQUEST", "Coord-a", "a", "Check this record")
            rt.deliver(team.session("a"), mid, team.state)
        records = [parse_fault_line(line) for line in rt.files.read_text(path).splitlines()]
        assert [record.reason for record in records] == [reason] * (1 if fail_append else episode + 1)
    assert len(failed) == int(fail_append)
    notes = [row for row in store.recent(limit=-1) if row["kind"] == "NOTE" and row["body"].startswith("fault ")]
    if fail_append:
        assert notes == []
    else:
        assert len(notes) == 1
        assert (notes[0]["sender"], notes[0]["target"], notes[0]["recipient"]) == (
            "ccdan", "orc", "Test Orchestrator"
        )
        assert notes[0]["body"] == (
            f"fault {reason} seen twice within 60 minutes, in {team.session('a').cwd} and {team.session('a').cwd}; "
            "owner codeteam2"
        )
