from collections.abc import Callable
from pathlib import Path

import pytest

from dan.adapters.files import LocalFiles
from dan.adapters.team_memory_files import TeamMemoryFiles
from dan.fakes.team_memory import FakeTeamMemory
from dan.model.retire_outcome import RetireOutcome
from dan.ports.team_memory import TeamMemory


@pytest.fixture(params=["memory", "files"])
def team_memory(request: pytest.FixtureRequest, tmp_path) -> TeamMemory:
    if request.param == "memory":
        return FakeTeamMemory()
    return TeamMemoryFiles(LocalFiles(), tmp_path)


@pytest.fixture
def failing_retire_memory() -> Callable[[list[RetireOutcome]], TeamMemory]:
    def make(outcomes: list[RetireOutcome]) -> TeamMemory:
        return FakeTeamMemory(retire_failures=outcomes)

    return make


@pytest.fixture
def store_state(team_memory: TeamMemory, tmp_path: Path) -> Callable[[], object]:
    def snapshot() -> object:
        records = (team_memory.decisions(), team_memory.decisions(replaced=True))
        if isinstance(team_memory, FakeTeamMemory):
            return records
        ledger = tmp_path / "ledger"
        paths = (ledger / "decisions.md", ledger / "decisions-replaced.md")
        return records, ledger.exists(), tuple(path.read_bytes() if path.exists() else None for path in paths)

    return snapshot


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


@pytest.fixture
def raw_handoff_memory(tmp_path):
    def store(seat: str, text: str):
        local = LocalFiles()
        path = tmp_path / "ledger" / "handoffs" / f"{seat}.md"
        local.ensure_folder(path.parent)
        local.write_atomic(path, text)
        return TeamMemoryFiles(local, tmp_path), path

    return store
