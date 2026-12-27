# codechi:test zut
from types import SimpleNamespace

import pytest

from dan.cli.cmd_up import cmd_up
from dan.fakes.terminals import FakeTerminals
from dan.testing import scheduler as loop
from dan.testing.commands import commands
from loop_support import make_runtime


@pytest.mark.parametrize("case", ["not-up", "down", "halted", "was-up"])
def test_cmd_up_if_was_up(exit_dialog_setup, case):
    team = exit_dialog_setup.team
    team.product = "demo"
    exit_dialog_setup.session.kind = "staff"
    terminals = FakeTerminals()
    rt = make_runtime(team, herdr=exit_dialog_setup.herdr, store=exit_dialog_setup.store, terminals=terminals)
    if case != "not-up":
        loop.files.write_text(team.dir / "up", "previous up")
    if case == "down":
        loop.files.write_text(team.dir / "down", "previous down")
    if case == "halted":
        team.ports.files.write_text(team.home / "HALTED", "halted")

    cmd_up(commands(), team, rt,
           SimpleNamespace(if_was_up=True, loop_only=False, targets=[], resume=True, no_loop=False))

    if case != "was-up":
        assert loop.files.exists(team.dir / "up") == (case != "not-up")
        if case != "not-up":
            assert loop.files.read_text(team.dir / "up") == "previous up"
        assert loop.files.exists(team.dir / "down") == (case == "down")
        if case == "down":
            assert loop.files.read_text(team.dir / "down") == "previous down"
        assert rt.hc_core.running == set()
        assert terminals.list() == []
        return

    assert rt.hc_core.running == {"dan-demo"}
    assert len(terminals.list({"dan.team": "demo", "dan.seat": "extract"})) == 1
    assert len(terminals.list({"dan.team": "demo", "dan.seat": "loop"})) == 1
