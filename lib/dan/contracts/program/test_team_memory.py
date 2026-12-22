from uuid import uuid4

import pytest

from dan.adapters.files import LocalFiles
from dan.adapters.net import HttpNet
from dan.adapters.team_memory_files import TeamMemoryFiles
from dan.adapters.team_memory_moot import MootTeamMemory
from dan.fakes.team_memory import FakeTeamMemory
from dan.ports.team_memory import TeamMemory


def _moot(request: pytest.FixtureRequest, questions: TeamMemory) -> TeamMemory:
    return MootTeamMemory(HttpNet(), f"dan-contract-{uuid4().hex}", f"p{uuid4().hex}", questions,
                          url=request.getfixturevalue("moot_url"))


@pytest.fixture(params=["memory", "files", "moot"])
def team_memory(request: pytest.FixtureRequest, tmp_path) -> TeamMemory:
    if request.param == "memory":
        return FakeTeamMemory()
    files = TeamMemoryFiles(LocalFiles(), tmp_path)
    return files if request.param == "files" else _moot(request, files)


@pytest.fixture(params=["memory", "files", "moot"])
def stray_memory(request: pytest.FixtureRequest, tmp_path) -> TeamMemory:
    if request.param == "memory":
        return FakeTeamMemory(stray_lines=["- not a question"])
    local = LocalFiles()
    local.write_atomic(tmp_path / "questions.md", "# Open questions for the user\n\n- not a question\n")
    files = TeamMemoryFiles(local, tmp_path)
    return files if request.param == "files" else _moot(request, files)
