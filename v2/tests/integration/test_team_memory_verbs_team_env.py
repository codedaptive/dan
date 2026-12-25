# codechi:test zit
from types import SimpleNamespace

import pytest

import codeteam2.program as program
from codeteam2.command_ports import command_ports
from dan.cli.cmd_decisions import cmd_decisions
from dan.cli.cmd_handoff import cmd_handoff
from dan.cli.cmd_milestone_status import cmd_milestone_status
from dan.model.decision import Decision
from dan.model.handoff import Handoff
from dan.model.milestone_status import MilestoneStatus


@pytest.mark.parametrize(
    "verb, command, args, caller, refused",
    [
        pytest.param("decisions", cmd_decisions, {"words": [], "replaced": False, "scope": "repo"},
                     "teamA", True, id="decisions-other-team"),
        pytest.param("milestone-status", cmd_milestone_status, {"text": [], "scope": "repo"},
                     "teamA", True, id="milestone-status-other-team"),
        pytest.param("handoff", cmd_handoff, {"read": "orc", "text": ""},
                     "teamA", True, id="handoff-other-team"),
        pytest.param("decisions", cmd_decisions, {"words": [], "replaced": False, "scope": "repo"},
                     "e2eteam", False, id="decisions-same-team"),
    ],
)
def test_memory_verbs_team_env(memory_program, monkeypatch, capsys, verb, command, args, caller, refused):
    manifest = memory_program.manifest
    team = program.open_team(manifest)
    team.memory.decide(Decision("scope", "2026-01-01", "orc", "team B decision"))
    team.memory.set_milestone_status(MilestoneStatus("2026-01-01", "orc", "team B status"))
    team.memory.write_handoff(Handoff("orc", "2026-01-01T00:00:00Z", "team B handoff"))
    ledger = team.home / "ledger"
    before = {path.relative_to(ledger): path.read_bytes() for path in ledger.rglob("*") if path.is_file()}
    monkeypatch.setenv("CODETEAM_TEAM", caller)
    ports = command_ports(lambda: str(manifest))

    if refused:
        with pytest.raises(SystemExit) as exc:
            command(ports, team, None, SimpleNamespace(**args))
        assert str(exc.value) == (
            f"codeteam2 {verb}: CODETEAM_TEAM=teamA is not team e2eteam of {manifest}; "
            "nothing was read or written."
        )
        assert capsys.readouterr() == ("", "")
    else:
        command(ports, team, None, SimpleNamespace(**args))
        assert capsys.readouterr().out == "- scope | 2026-01-01 | orc | team B decision\n"

    assert {path.relative_to(ledger): path.read_bytes() for path in ledger.rglob("*") if path.is_file()} == before
