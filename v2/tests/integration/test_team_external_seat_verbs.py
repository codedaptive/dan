# codechi:test zit
from argparse import Namespace

import pytest

from dan.cli.cmd_decide import cmd_decide
from dan.cli.cmd_handoff import cmd_handoff
from dan.cli.cmd_milestone_status import cmd_milestone_status
from dan.model.handoff import Handoff


@pytest.mark.parametrize("case,session,roles", [
    ("write", "Backporter", {}),
    ("read", "orc", {}),
    ("import", "orc", {}),
    ("no-home", "orc", {}),
    ("decide", "Backporter", {}),
    ("milestone", "Backporter", {}),
    ("decide-denied", "Backporter", {"Backporter": "test-runner"}),
])
def test_team_external_seat_verbs(external_seat_verbs, case, tmp_path, monkeypatch):
    team, ports, output = external_seat_verbs
    match case:
        case "write":
            cmd_handoff(ports, team, None, Namespace(read=None, text="Ready to backport"))
            assert team.memory.handoff("Backporter").text == "Ready to backport"
        case "read":
            team.memory.write_handoff(Handoff("Backporter", "2025-12-31", "Stored handoff"))
            cmd_handoff(ports, team, None, Namespace(read="Backporter"))
            assert output == ["Stored handoff"]
        case "import":
            old = tmp_path / "backporter/ledger/reports/handoff.md"
            old.parent.mkdir(parents=True)
            old.write_text("Old handoff")
            cmd_handoff(ports, team, None, Namespace(read="Backporter"))
            assert output == ["Old handoff"]
            assert team.memory.handoff("Backporter").text == "Old handoff"
        case "no-home":
            monkeypatch.chdir(tmp_path)
            stray = tmp_path / "ledger/reports/handoff.md"
            stray.parent.mkdir(parents=True)
            stray.write_text("Someone else's handoff")
            cmd_handoff(ports, team, None, Namespace(read="Drifter"))
            assert output == ["No handoff for Drifter."]
            assert team.memory.handoff("Drifter") is None
        case "decide":
            cmd_decide(ports, team, None, Namespace(scope="repo", by=None, subject="release", text=["ship"]))
            assert [decision.who for decision in team.memory.decisions()] == ["Backporter"]
        case "milestone":
            cmd_milestone_status(ports, team, None, Namespace(scope="repo", text=["on", "track"]))
            assert team.memory.milestone_status().who == "Backporter"
        case "decide-denied":
            with pytest.raises(SystemExit, match="role=test-runner needed=read-write held=none"):
                cmd_decide(ports, team, None, Namespace(scope="repo", by=None, subject="release", text=["ship"]))
            assert team.memory.decisions() == []
