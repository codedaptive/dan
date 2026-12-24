from pathlib import Path

import pytest

from dan.fakes.team_memory import FakeTeamMemory
from dan.ports.team_memory import TeamMemory
from dan.program.team_memory import team_memory as build_repo


_Stores = tuple[TeamMemory, TeamMemory, TeamMemory, TeamMemory]


@pytest.fixture(params=["memory", "repo-files"])
def scope_stores(request: pytest.FixtureRequest, tmp_path: Path) -> _Stores:
    if request.param == "memory":
        return FakeTeamMemory(), FakeTeamMemory(central=True), FakeTeamMemory(central=True), FakeTeamMemory()
    user_home = tmp_path / "home"
    user_home.mkdir()
    repo = build_repo({"product": "a", "memory": {"backend": "files"}}, str(tmp_path / "a.toml"),
                      tmp_path / "team-a", user_home)
    central = FakeTeamMemory(central=True)
    other = FakeTeamMemory(central=True)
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
