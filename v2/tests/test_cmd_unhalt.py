# codechi:test zut
from types import SimpleNamespace

from dan.cli.cmd_unhalt import cmd_unhalt
from dan.testing import scheduler as loop
from dan.testing.commands import commands


def test_cmd_unhalt(exit_dialog_setup):
    setup = exit_dialog_setup
    team, rt, seat = setup.team, setup.rt, setup.session
    team.product = "demo"
    seat.kind = "staff"
    team._write_state({seat.key: {"sid": "sid-1"}})
    loop.files.write_text(team.home / "HALTED", "halted")
    cmd_unhalt(commands(), team, rt, SimpleNamespace(targets=[]))
    assert not loop.files.exists(team.home / "HALTED")
    assert rt.hc_core.running == {"dan-demo"}
    assert len(rt.terminals.list({"dan.team": "demo", "dan.seat": "loop"})) == 1
    assert len(rt.terminals.list({"dan.team": "demo", "dan.seat": seat.agent})) == 1
    assert any("(resume)" in line for line in setup.logs)
