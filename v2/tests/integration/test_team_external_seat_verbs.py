# codechi:test zit
from argparse import Namespace
from dataclasses import replace
from unittest.mock import patch

import pytest

from dan.cli.cmd_decide import cmd_decide
from dan.cli.cmd_handoff import cmd_handoff
from dan.cli.cmd_launch import cmd_launch
from dan.cli.cmd_milestone_status import cmd_milestone_status
from dan.cli.cmd_say import cmd_say
from dan.fakes.team_memory import FakeTeamMemory
from dan.model.handoff import Handoff
from dan.team.team import Team
from dan.testing.commands import commands
from loop_support import make_runtime


@pytest.mark.parametrize("case,session,roles", [
    ("write", "Backporter", {}),
    ("read", "orc", {}),
    pytest.param("read-shared", "orc", {}, id="read-shared"),
    pytest.param("read-unique", "orc", {"alpha": "backporter"}, id="read-unique"),
    pytest.param("decide-shared", "Orchestrator-alpha", {}, id="decide-shared"),
    pytest.param("handoff-shared-caller", "Orchestrator-alpha", {}, id="handoff-shared-caller"),
    pytest.param("milestone-shared", "Orchestrator-alpha", {}, id="milestone-shared"),
    ("no-home", "orc", {}),
    ("decide", "Backporter", {}),
    ("milestone", "Backporter", {}),
    ("decide-denied", "Backporter", {"Backporter": "test-runner"}),
    ("say-refused", "Backporter", {}),
])
def test_team_external_seat_verbs(external_seat_verbs, case, tmp_path, team_inputs):
    team, ports, output = external_seat_verbs
    if case in ("read-shared", "decide-shared", "handoff-shared-caller", "milestone-shared"):
        team = Team(*team_inputs(tmp_path, lanes=["alpha"], env={"HOME": str(tmp_path)}, manifest={
            "seats": {"orchestrator": "Orchestrator-alpha", "coordinator": "Orchestrator"},
        }))
        team.memory = FakeTeamMemory()
    match case:
        case "write":
            cmd_handoff(ports, team, None, Namespace(read=None, text="Ready to backport"))
            assert team.memory.handoff("Backporter").text == "Ready to backport"
        case "read":
            team.memory.write_handoff(Handoff("Backporter", "2025-12-31T00:00:00Z", "Stored handoff"))
            cmd_handoff(ports, team, None, Namespace(read="Backporter"))
            assert output == ["Stored handoff"]
        case "read-shared":
            with patch.object(team.memory, "handoff", wraps=team.memory.handoff) as read, \
                    patch.object(team.memory, "write_handoff", wraps=team.memory.write_handoff) as write:
                with pytest.raises(SystemExit) as exc:
                    cmd_handoff(ports, team, None, Namespace(read="Orchestrator-alpha"))
                assert str(exc.value) == (
                    "codeteam2 handoff: Orchestrator-alpha is the name of seats orc and alpha; "
                    "nothing was read or written."
                )
                read.assert_not_called()
                write.assert_not_called()
            assert team.memory.handoff("orc") is None
            assert team.memory.handoff("alpha") is None
            assert output == []
        case "read-unique":
            team.memory.write_handoff(Handoff("alpha", "2025-12-31T00:00:00Z", "Alpha handoff"))
            cmd_handoff(ports, team, None, Namespace(read="Coordinator-alpha"))
            assert output == ["Alpha handoff"]
        case "decide-shared":
            with pytest.raises(SystemExit) as exc:
                cmd_decide(ports, team, None, Namespace(scope="repo", by=None, subject="release", text=["ship"]))
            assert str(exc.value) == (
                "codeteam2 decide: CODETEAM_SESSION=Orchestrator-alpha is the name of seats orc and alpha; "
                "nothing was read or written."
            )
            assert team.memory.decisions() == []
            assert output == []
        case "handoff-shared-caller":
            with pytest.raises(SystemExit) as exc:
                cmd_handoff(ports, team, None, Namespace(read=None, text="x"))
            assert str(exc.value) == (
                "codeteam2 handoff: CODETEAM_SESSION=Orchestrator-alpha is the name of seats orc and alpha; "
                "nothing was read or written."
            )
            assert team.memory.handoff("orc") is None
            assert team.memory.handoff("alpha") is None
            assert output == []
        case "milestone-shared":
            with pytest.raises(SystemExit) as exc:
                cmd_milestone_status(ports, team, None, Namespace(scope="repo", text=["on", "track"]))
            assert str(exc.value) == (
                "codeteam2 milestone-status: CODETEAM_SESSION=Orchestrator-alpha is the name of seats orc and alpha; "
                "nothing was read or written."
            )
            assert team.memory.milestone_status() is None
            assert output == []
        case "no-home":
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
        case "say-refused":
            ports = replace(ports, channels=lambda own: own.ports.seats)
            rt = make_runtime(team)
            files = team.ports.files
            before = {path: files.read_bytes(path) for path in files.walk_files(team.home)}
            args = Namespace(channel="general", sender="Backporter", type="NOTE", to="orc", text=["hello"])
            with pytest.raises(SystemExit, match="names no session of team"):
                cmd_say(ports, team, rt, args)
            assert rt.store.rows == {}
            assert {path: files.read_bytes(path) for path in files.walk_files(team.home)} == before
            assert output == []
            ports.post.assert_not_called()


@pytest.mark.parametrize("target", [pytest.param("Backporter", id="external-refused")])
def test_cmd_launch_external_seat(external_seat_team, target):
    rt = make_runtime(external_seat_team)
    args = Namespace(targets=[target], now=False, resume=False)
    with pytest.raises(SystemExit, match="^unknown session Backporter$"):
        cmd_launch(commands(), external_seat_team, rt, args)
    assert rt.terminals.list() == []
