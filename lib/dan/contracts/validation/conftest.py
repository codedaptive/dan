from pathlib import Path
from uuid import uuid4

import pytest

from dan.adapters.files import LocalFiles
from dan.adapters.team_memory_files import TeamMemoryFiles
from dan.adapters.team_memory_moot import MootTeamMemory
from dan.contracts.validation.bound_net import BoundNet
from dan.contracts.validation.moot_server import moot_server  # noqa: F401
from dan.contracts.validation.other_moot_server import other_moot_server  # noqa: F401
from dan.contracts.validation.scratch_moot_record import ScratchMoot
from dan.ports.team_memory import TeamMemory
from dan.program.team_memory import central_memory as build_central
from dan.program.team_memory import team_memory as build_repo


def _moot(tmp_path: Path, server: ScratchMoot) -> TeamMemory:
    questions = TeamMemoryFiles(LocalFiles(), tmp_path)
    return MootTeamMemory(BoundNet(server), f"dan-contract-{uuid4().hex}", f"p{uuid4().hex}",
                          questions, url=server.url)


@pytest.fixture
def team_memory(tmp_path: Path, moot_server: ScratchMoot) -> TeamMemory:
    return _moot(tmp_path, moot_server)


@pytest.fixture
def blank_who() -> bool:
    return True


@pytest.fixture
def other_memory(tmp_path_factory: pytest.TempPathFactory, other_moot_server: ScratchMoot) -> TeamMemory:
    return _moot(tmp_path_factory.mktemp("other"), other_moot_server)


@pytest.fixture
def stray_memory(tmp_path: Path, moot_server: ScratchMoot) -> TeamMemory:
    LocalFiles().write_atomic(tmp_path / "questions.md", "# Open questions for the user\n\n- not a question\n")
    return _moot(tmp_path, moot_server)


@pytest.fixture
def scope_stores(tmp_path: Path, moot_server: ScratchMoot,
                 other_moot_server: ScratchMoot) -> tuple[TeamMemory, TeamMemory, TeamMemory, TeamMemory]:
    team = f"dan-contract-{uuid4().hex}"
    other_team = f"dan-contract-{uuid4().hex}"
    user_home = tmp_path / "home"
    user_home.mkdir()
    machine = tmp_path / "machine.toml"
    machine.write_text(f'[memory.central]\nbackend = "moot"\nurl = "{other_moot_server.url}"\n')
    repo = build_repo({"product": team, "memory": {"backend": "moot", "repo_url": moot_server.url}},
                      str(tmp_path / "a.toml"), tmp_path / "team-a", user_home, net=BoundNet(moot_server))
    central = build_central(team, tmp_path / "team-a", machine,
                            repo_url=moot_server.url, net=BoundNet(other_moot_server))
    other = build_central(other_team, tmp_path / "team-b", machine,
                          repo_url=moot_server.url, net=BoundNet(other_moot_server))
    other_repo = build_repo({"product": other_team, "memory": {"backend": "moot", "repo_url": moot_server.url}},
                            str(tmp_path / "b.toml"), tmp_path / "team-b", user_home, net=BoundNet(moot_server))
    return repo, central, other, other_repo
