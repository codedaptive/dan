# codechi:test zit
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from dan.cli.cmd_handoff import cmd_handoff
from dan.fakes.memory_check_table import MemoryCheckTable
from dan.testing.commands import commands


@pytest.mark.parametrize("name", ["orc", "Orc-Codeteam", "Twin", "Nobody"])
def test_cmd_handoff_refusal_hides_target(memory_verbs, monkeypatch, name):
    s = memory_verbs("kong")
    kong, orc = s.team.session("kong"), s.team.session("orc")
    session = s.team.session
    monkeypatch.setattr(s.team, "session", lambda key: kong if key == "Twin" else session(key))
    monkeypatch.setattr(s.team, "answering", lambda key: [kong, orc] if key == "Twin" else [session(key)])
    s.team.memory.handoff = Mock(wraps=s.team.memory.handoff)
    ports = commands(env={"CODETEAM_SESSION": "kong"}, out=s.output.append, err=s.output.append,
                     memory_check=MemoryCheckTable(
                         seat="kong", seats={"kong": "spec-guard", "orc": "repo-orchestrator"},
                         access={"spec-guard": {"repo": "read-write", "handoff": "own"}}))
    codes = []
    for target in ("orc", name):
        with pytest.raises(SystemExit) as exc:
            cmd_handoff(ports, s.team, None, SimpleNamespace(read=target, text=""))
        codes.append(exc.value.code)
    s.team.memory.handoff.assert_not_called()
    assert not s.output
    assert codes[0] == codes[1]
    for code in codes:
        assert "cannot use read for handoff" in code
        assert "no session named" not in code and "is the name of seats" not in code
