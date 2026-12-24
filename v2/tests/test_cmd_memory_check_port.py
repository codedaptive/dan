# codechi:test zut
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

import codeteam2.command_ports as command_ports_module
from codeteam2.command_ports import command_ports


@pytest.mark.parametrize("extra", [{}, {"target": "kong"}, {"agent": "port-coder-1"}])
def test_cmd_memory_check_port(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, extra: dict) -> None:
    calls = []

    def verb_access(manifest, environ, scope, kind, action, **keywords):
        calls.append((manifest, environ, scope, kind, action, keywords))
        return "refused by fake"

    session = SimpleNamespace(cmd_await=Mock(), post=Mock(), _someone_inside=Mock())
    monkeypatch.setattr(command_ports_module.program, "loop_session", lambda: session)
    monkeypatch.setattr(command_ports_module, "verb_access", verb_access)
    monkeypatch.setenv("HOME", str(tmp_path / "home"))
    manifest = tmp_path / "team.toml"
    manifest.write_text('product = "e2eteam"\norc_agent = "repo-orchestrator"\n')
    ports = command_ports(lambda: str(manifest))
    assert ports.memory_check("repo", "handoff", "read", **extra) == "refused by fake"
    [(team, environ, scope, kind, action, keywords)] = calls
    assert (scope, kind, action) == ("repo", "handoff", "read")
    assert keywords["target"] == extra.get("target")
    assert keywords["agent"] == extra.get("agent")
    assert keywords["machine_toml"] == tmp_path / "home" / ".codeteam" / "machine.toml"
    assert keywords["manifest_path"] == manifest
    assert keywords["files"] is ports.files
    assert (team["product"], team["orc_agent"]) == ("e2eteam", "repo-orchestrator")
    assert environ["HOME"] == str(tmp_path / "home")
