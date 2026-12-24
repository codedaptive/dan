from pathlib import Path

import pytest

from dan.fakes.team_memory import FakeTeamMemory
from dan.ports.team_memory import TeamMemory
from dan.program.team_memory import central_memory as build_central
from dan.program.team_memory import team_memory as build_repo


_Stores = tuple[TeamMemory, TeamMemory, TeamMemory, TeamMemory]


@pytest.fixture(params=["memory", "files"])
def scope_stores(request: pytest.FixtureRequest, tmp_path: Path) -> _Stores:
    if request.param == "memory":
        return FakeTeamMemory(), FakeTeamMemory(central=True), FakeTeamMemory(central=True), FakeTeamMemory()
    user_home = tmp_path / "home"
    user_home.mkdir()
    machine = tmp_path / "machine.toml"
    machine.write_text(f'[memory.central]\nbackend = "files"\nfolder = "{tmp_path / "central"}"\n')
    repo = build_repo({"product": "a", "memory": {"backend": "files"}}, str(tmp_path / "a.toml"),
                      tmp_path / "team-a", user_home)
    central = build_central("a", tmp_path / "team-a", user_home, machine, repo_url=None)
    other = build_central("b", tmp_path / "team-b", user_home, machine, repo_url=None)
    other_repo = build_repo({"product": "b", "memory": {"backend": "files"}}, str(tmp_path / "b.toml"),
                            tmp_path / "team-b", user_home)
    return repo, central, other, other_repo


@pytest.fixture
def repo_memory(scope_stores: _Stores) -> TeamMemory:
    return scope_stores[0]


@pytest.fixture
def central_memory(scope_stores: _Stores) -> TeamMemory:
    return scope_stores[1]


@pytest.fixture
def other_team_central(scope_stores: _Stores) -> TeamMemory:
    return scope_stores[2]


@pytest.fixture
def other_team_repo(scope_stores: _Stores) -> TeamMemory:
    return scope_stores[3]
