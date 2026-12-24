import pytest

from dan.adapters.files import LocalFiles
from dan.adapters.team_memory_files import TeamMemoryFiles
from dan.fakes.team_memory import FakeTeamMemory
from dan.model.handoff import Handoff
from dan.ports.team_memory import TeamMemory


@pytest.fixture(params=["memory", "files"])
def team_memory(request: pytest.FixtureRequest, tmp_path) -> TeamMemory:
    if request.param == "memory":
        return FakeTeamMemory()
    return TeamMemoryFiles(LocalFiles(), tmp_path)


@pytest.fixture
def other_memory(team_memory: TeamMemory, tmp_path_factory: pytest.TempPathFactory) -> TeamMemory:
    if isinstance(team_memory, FakeTeamMemory):
        return FakeTeamMemory()
    return TeamMemoryFiles(LocalFiles(), tmp_path_factory.mktemp("other"))


@pytest.fixture
def blank_who() -> bool:
    return False


@pytest.fixture(params=["memory", "files"])
def stray_memory(request: pytest.FixtureRequest, tmp_path) -> TeamMemory:
    if request.param == "memory":
        return FakeTeamMemory(stray_lines=["- not a question"])
    local = LocalFiles()
    local.write_atomic(tmp_path / "questions.md", "# Open questions for the user\n\n- not a question\n")
    return TeamMemoryFiles(local, tmp_path)


@pytest.fixture(params=["memory", "files"])
def dated_handoff_memory(request: pytest.FixtureRequest, tmp_path) -> TeamMemory:
    if request.param == "memory":
        memory = FakeTeamMemory()
        memory.write_handoff(Handoff("A", "2026-01-01", "Old"))
        return memory
    local = LocalFiles()
    local.ensure_folder(tmp_path / "ledger" / "handoffs")
    local.write_atomic(tmp_path / "ledger" / "handoffs" / "A.md", "2026-01-01\nOld")
    return TeamMemoryFiles(local, tmp_path)
