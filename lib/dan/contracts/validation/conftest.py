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


def _moot(tmp_path: Path, server: ScratchMoot) -> TeamMemory:
    questions = TeamMemoryFiles(LocalFiles(), tmp_path)
    return MootTeamMemory(BoundNet(server), f"dan-contract-{uuid4().hex}", f"p{uuid4().hex}",
                          questions, url=server.url)


@pytest.fixture
def team_memory(tmp_path: Path, moot_server: ScratchMoot) -> TeamMemory:
    return _moot(tmp_path, moot_server)


@pytest.fixture
def other_memory(tmp_path_factory: pytest.TempPathFactory, other_moot_server: ScratchMoot) -> TeamMemory:
    return _moot(tmp_path_factory.mktemp("other"), other_moot_server)


@pytest.fixture
def stray_memory(tmp_path: Path, moot_server: ScratchMoot) -> TeamMemory:
    LocalFiles().write_atomic(tmp_path / "questions.md", "# Open questions for the user\n\n- not a question\n")
    return _moot(tmp_path, moot_server)
