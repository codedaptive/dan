# codechi:test zut
import re
from pathlib import Path
from types import SimpleNamespace

import pytest

from dan.runtime.doors import integration
from dan.runtime.doors.checks import refuse_if_landing


class FakeTeam:
    def __init__(self, manifest_data):
        self.m = manifest_data
        self.manifest = "/x/team.toml"


def test_promote_refuses_land_team_before_loading():
    calls = []
    files = SimpleNamespace(exists=lambda path: calls.append(path))
    session = SimpleNamespace(ports=SimpleNamespace(files=files), _TEAM_LOCK=None)
    team = FakeTeam({"land": {"enabled": True}})
    team.team_file = Path("/x/team/team.json")

    with pytest.raises(SystemExit) as exc:
        integration.cmd_promote(session, team, None)

    assert calls == []
    message = str(exc.value)
    assert "codeteam-land /x/team.toml join <name>" in message
    assert "codeteam-land /x/team.toml squash <zone>" in message
    assert "land <work order>" not in message
    assert not re.search(r"codeteam-land[^\n`]*\bpromote\b", message)


@pytest.mark.parametrize("manifest_data", [{}, {"land": {"enabled": False}}], ids=["absent", "disabled"])
def test_refuse_promote_allows_teams_without_landing(manifest_data):
    assert refuse_if_landing(FakeTeam(manifest_data), "promote") is None


def test_refuse_push_up_names_landing_commands():
    with pytest.raises(SystemExit) as exc:
        refuse_if_landing(FakeTeam({"land": {"enabled": True}}), "push-up")

    message = str(exc.value)
    assert "codeteam-land /x/team.toml join <name>" in message
    assert "codeteam-land /x/team.toml squash <zone>" in message
    assert "land <work order>" not in message
    assert not re.search(r"codeteam-land[^\n`]*\bpromote\b", message)
