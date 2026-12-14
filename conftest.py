import pytest

pytest_plugins = ["dan.testing"]


@pytest.fixture
def shared_files(tmp_path):
    from dan.testing import shared_files
    return shared_files(tmp_path)


@pytest.fixture
def cleanup_ports(shared_files):
    from dan.testing.worktrees import CleanupServices
    return CleanupServices(shared_files)
