from functools import partial
from pathlib import Path

import pytest

from dan.fakes.clock import FakeClock
from dan.fakes.files import FakeFiles
from dan.fakes.team_memory import FakeTeamMemory
from dan.ports.team_memory import TeamMemory
from dan.program.team_memory import team_memory as build_repo
from dan.program.verb_access import verb_access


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


@pytest.fixture
def other_team_access():
    files = FakeFiles("/scratch/catalog/products/team-b", clock=FakeClock())
    machine = Path("/scratch/machine.toml")
    files.write_text(machine, '[memory.policy]\ncatalog = "/scratch/catalog"\n')
    files.write_text(Path("/scratch/catalog/products/team-b/memory-access.toml"),
                     '[memory-access.repo-orchestrator]\nrepo = "read-write"\n'
                     'central = "read-write"\nhandoff = "team"\n')
    manifest = {"product": "team-b", "assistants": [{"name": "lead", "agent": "repo-orchestrator"}]}
    return partial(verb_access, manifest, {"CODETEAM_SESSION": "lead", "CODETEAM_TEAM": "team-a"},
                   machine_toml=machine, manifest_path=Path("/scratch/team.toml"), files=files)
