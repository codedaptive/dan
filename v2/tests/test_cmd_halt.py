# codechi:test rit
"""Halt cleans only the halted team's disposable zone folders."""

from dataclasses import replace
from functools import partial
from pathlib import Path
from types import SimpleNamespace

import pytest


from dan.cli.cmd_halt import cmd_halt
from dan.failures.parse_fault_line import parse_fault_line
from dan.paths.fault_log import fault_log_path
from dan.testing import scheduler as loop
from dan.testing.scheduler_codex import seat_harness_stand_in
from loop_support import Clock, FakeHerdr




@pytest.mark.parametrize(
    ("case", "v55"),
    [
        pytest.param("halted-build-output", False, id="v54-build-output"),
        pytest.param("source-and-ledger", False, id="source-and-ledger"),
        pytest.param("other-team", False, id="other-team"),
        pytest.param("halted-build-output", True, id="v55-build-output"),
        pytest.param("someone-inside", False, id="someone-inside"),
        pytest.param("not-own-work-tree", False, id="not-own-work-tree"),
        pytest.param("held", False, id="held-skipped"),
        pytest.param("exit-2", False, id="exit-2-failed"),
    ],
)
def test_cmd_halt(halt_teams, capsys, case, v55):
    setup = halt_teams(case, v55)
    roots, zones = setup.roots, setup.zones
    files = setup.commands.files
    cmd_halt(setup.commands, setup.teams[0], setup.rt, SimpleNamespace(reason="test halt", wait=0, grace=0))

    assert {run.env.get("ZONE_CLEAN_NO_WAIT") for run in setup.runs} == {"1"}
    if case in ("held", "exit-2"):
        out = capsys.readouterr().out.splitlines()
        held = [line for line in out if "held by pid 4242 (zone-tool test loop)" in line]
        failed = [line for line in out if "make zone-clean failed in" in line]
        assert [sum(str(zone) in line for line in (held if case == "held" else failed)) for zone in zones[0]] == [1, 1]
        assert (held if case == "exit-2" else failed) == []
        assert sorted(run.cwd for run in setup.runs) == sorted(str(zone) for zone in zones[0])
    elif case == "halted-build-output":
        assert [str(zone / output) for zone in zones[0] for output in ("cargo-target", "target", ".build")
                if files.exists(zone / output)] == []
    elif case == "source-and-ledger":
        assert [files.read_bytes(zone / "source.txt") for zone in zones[0]] == [b"tracked source\n"] * 2
        assert [files.read_bytes(roots[0] / "workcrews" / lane / "ledger" / "orders" / "order.txt")
                for lane in ("alpha", "beta")] == [b"ledger contents\n"] * 2
    elif case in ("someone-inside", "not-own-work-tree"):
        kept = {"workcrews/alpha/fixture-exchange-alpha/" + output + "/artifact"
                for output in ("cargo-target", "target", ".build")}
        if case == "not-own-work-tree":
            kept |= {"workcrews/alpha/" + output + "/artifact" for output in ("cargo-target", "target", ".build")}
        assert {path.relative_to(roots[0]).as_posix() for path in files.walk_files(roots[0]) if path.name == "artifact"} == kept
        if case == "someone-inside":
            assert [line for line in capsys.readouterr().out.splitlines()
                    if "left build output" in line and str(zones[0][0]) in line] != []
    else:
        assert [setup.teams[1].ports.files.read_bytes(zone / output / "artifact") for zone in zones[1]
                for output in ("cargo-target", "target", ".build")] == [b"build output\n"] * 6


def test_cmd_halt_codex_trust(halt_teams, tmp_path, monkeypatch, capsys):
    setup = halt_teams("source-and-ledger", False)
    team, rt = setup.teams[0], setup.rt
    session = team.sessions()[0]
    rt.herdr = FakeHerdr({session.agent: "working"})
    rt.herdr.births[session.agent] = 1000.0
    rt.herdr.screen = (Path(__file__).parent / "fixtures" / "codex" / "panes" / "hook-trust-prompt.txt").read_text()
    rt.seat_harness = seat_harness_stand_in({session.key: "codex"})
    rt.ports = replace(rt.ports, child_env=partial(dict, HOME=str(tmp_path / "home")))
    team.save_state({session.key: {"starting_at": 1000.0, "identity": rt.herdr.agent_identity(session.agent)}})
    clock = Clock()
    monkeypatch.setattr(loop.clock, "now", clock.now)
    with pytest.raises(SystemExit):
        cmd_halt(replace(setup.commands, clock=clock), team, rt, SimpleNamespace(reason="test", wait=6, grace=0))
    assert rt.herdr.keys == []
    assert rt.herdr.key_groups == []
    assert rt.herdr.prompts == []
    path = fault_log_path(rt.ports.child_env()["HOME"])
    assert rt.files.exists(path)
    lines = rt.files.read_text(path).splitlines()
    assert len(lines) == 1
    fault = parse_fault_line(lines[0])
    assert fault is not None
    assert (fault.reason, fault.tool, fault.folder) == ("codex-trust-prompt", "codeteam2", str(session.cwd))
    assert any(session.display in line and "not halted" in line for line in capsys.readouterr().out.splitlines())
