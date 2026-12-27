# codechi:test zut
from types import SimpleNamespace

import pytest

from dan.cli.cmd_ensure_loop import cmd_ensure_loop
from dan.fakes.terminals import FakeTerminals
from dan.team.constants import CODETEAM2
from dan.testing import scheduler as loop
from dan.testing.commands import commands
from loop_support import make_runtime


@pytest.mark.parametrize("case", ["not-up", "down", "halted", "start", "alive"])
def test_cmd_ensure_loop(exit_dialog_setup, case):
    team = exit_dialog_setup.team
    team.product = "demo"
    starts = []
    def on_start(address, argv, env):
        starts.append((address, set(rt.hc_core.running)))
    terminals = FakeTerminals(on_start=on_start)
    rt = make_runtime(team, terminals=terminals)
    labels = {"dan.team": "demo", "dan.seat": "loop"}
    previous = None
    if case == "alive":
        previous = terminals.run("old-loop", str(team.data.root), ["old"], labels=labels)
        loop.files.write_text(team.dir / "heartbeat", str(int(loop.clock.now() - 30)))
        starts.clear()
    if case != "not-up":
        loop.files.write_text(team.dir / "up", "up")
    if case == "down":
        loop.files.write_text(team.dir / "down", "down")
    if case == "halted":
        team.ports.files.write_text(team.home / "HALTED", "halted")
    cmd_ensure_loop(commands(), team, rt, SimpleNamespace())
    if case in ("not-up", "down", "halted"):
        assert rt.hc_core.running == set()
        assert starts == []
        return
    assert rt.hc_core.running == {"dan-demo"}
    if case == "alive":
        assert starts == []
        assert [t.address for t in terminals.list(labels)] == [previous.address]
        return
    assert len(starts) == 1
    assert starts[0][1] == {"dan-demo"}
    term = terminals.list(labels)[0]
    assert term.address == starts[0][0]
    assert term.cwd == str(team.data.root)
    assert term.argv == (str(CODETEAM2), "run", str(team.manifest))
