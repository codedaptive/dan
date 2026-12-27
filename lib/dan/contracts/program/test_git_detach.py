"""Read working-tree content from real and in-memory Git repositories."""
from pathlib import Path

import pytest

from dan.fakes.git import FakeGit


@pytest.fixture
def working_file(repository):
    def read(name: str) -> bytes:
        if isinstance(repository.git, FakeGit):
            return repository.git.working(repository.repo).files[name]
        return (Path(repository.repo) / name).read_bytes()

    return read
