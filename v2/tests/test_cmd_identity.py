"""CLI halt and down must respect the running session identity."""
from types import SimpleNamespace

import pytest
from codeteam2.cli.cmd_down import cmd_down
from codeteam2.cli.cmd_halt import cmd_halt
from dan.testing import scheduler as loop

from conftest import (
    SCREEN_EMPTY,
    SCREEN_TYPED,
    Clock,
    FakeHerdr,
    integration_module,
)


@integration_module
@pytest.mark.parametrize("case", [pytest.param("nudge", id="mismatch"), pytest.param("dialog", id="dialog-mismatch")])
def test_cmd_halt_nudge_identity(halt_teams, monkeypatch, capsys, case):
    setup = halt_teams("source-and-ledger", False)
    team, rt = setup.teams[0], setup.rt
    session = team.sessions()[0]
    rt.herdr = FakeHerdr({session.agent: "working"})
    rt.herdr.births[session.agent] = 1001.0
    rt.herdr.screen = SCREEN_TYPED
    if case == "dialog":
        rt.herdr.reads = ["Exit and stop tasks"] * 3
    team.save_state({session.key: {"starting_at": 1000.0, "identity": {"pid": 4100, "birth": 1000.0}}})
    clock = Clock()
    monkeypatch.setattr("time.time", clock.now)
    monkeypatch.setattr("time.sleep", clock.sleep)
    monkeypatch.setattr(loop.clock, "now", clock.now)

    with pytest.raises(SystemExit):
        cmd_halt(team, rt, SimpleNamespace(reason="test", wait=6, grace=0))
    assert [text for target, text in rt.herdr.prompts if target == session.agent and text == "/exit"] == []
    assert rt.herdr.keys == []
    output = capsys.readouterr().out
    if case == "nudge":
        assert "not interrupted" in output
    else:
        assert team.load_state()[session.key]["unknown_owner"] == "unknown owner: 4100"
        assert any("unknown owner: 4100" in line and "not answered" in line for line in output.splitlines())


@pytest.mark.parametrize(
    ("birth", "closed"),
    [pytest.param(1001.0, [], id="unknown-owner"), pytest.param(1000.0, ["w1"], id="matched")],
)
def test_cmd_down_close_identity(exit_dialog_setup, monkeypatch, capsys, birth, closed):
    setup = exit_dialog_setup
    setup.herdr.screen = SCREEN_EMPTY
    setup.herdr.births["extract"] = birth
    setup.team.save_state({"extract": {"starting_at": 1000.0, "identity": {"pid": 4100, "birth": 1000.0}}})
    monkeypatch.setattr("time.sleep", lambda _: None)

    cmd_down(setup.team, setup.rt, SimpleNamespace(close=True))

    assert setup.herdr.workspace_closes == closed
    if not closed:
        output = capsys.readouterr().out
        assert "workspace" in output and "kept" in output and "unknown owner" in output
    else:
        assert setup.herdr.prompts == [("extract", "/exit")]
