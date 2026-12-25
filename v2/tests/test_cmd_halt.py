# codechi:test rit
"""Halt cleans only the halted team's disposable zone folders."""

from types import SimpleNamespace

import pytest


from dan.cli.cmd_halt import cmd_halt




@pytest.mark.parametrize(
    ("case", "enabled"),
    [
        pytest.param("halted-build-output", False, id="disabled-build-output"),
        pytest.param("source-and-ledger", False, id="source-and-ledger"),
        pytest.param("other-team", False, id="other-team"),
        pytest.param("halted-build-output", True, id="enabled-build-output"),
        pytest.param("someone-inside", False, id="someone-inside"),
        pytest.param("not-own-work-tree", False, id="not-own-work-tree"),
    ],
)
def test_cmd_halt(halt_teams, capsys, case, enabled):
    setup = halt_teams(case, enabled)
    roots, zones = setup.roots, setup.zones
    files = setup.commands.files
    cmd_halt(setup.commands, setup.teams[0], setup.rt, SimpleNamespace(reason="test halt", wait=0, grace=0))

    if case == "halted-build-output":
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
