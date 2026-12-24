# codechi:test zut
from pathlib import Path
from types import SimpleNamespace

import pytest

import codeteam2.central_team_memory as binding
from dan.fakes.team_memory import FakeTeamMemory


@pytest.mark.parametrize("manifest,repo_url", [
    ({"memory": {"repo_url": "repo-store"}}, "repo-store"),
    ({}, None),
    ({"memory": "not-a-table"}, None),
])
def test_central_team_memory(manifest, repo_url, tmp_path, monkeypatch):
    calls = []

    def central_memory(team, team_home, machine_toml, *, repo_url):
        calls.append((team, team_home, machine_toml, repo_url))
        return FakeTeamMemory(central=True)

    monkeypatch.setattr(binding, "central_memory", central_memory)
    monkeypatch.setenv("HOME", str(tmp_path / "home"))
    team = SimpleNamespace(product="team-a", home=tmp_path / "team", data=SimpleNamespace(manifest=manifest))
    memory = binding.central_team_memory(team)
    assert calls == []
    if manifest.get("memory") == "not-a-table":
        return
    assert memory.decisions() == []
    assert calls == [("team-a", tmp_path / "team", Path(tmp_path / "home" / ".codeteam" / "machine.toml"), repo_url)]
