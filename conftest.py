import os
import sys

import pytest

# The plugin itself is imported before pytest creates its temporary directory.
_original_bytecode = sys.dont_write_bytecode
sys.dont_write_bytecode = True

pytest_plugins = ["dan.testing"]


def pytest_sessionstart(session):
    prefix = session.config._tmp_path_factory.mktemp("bytecode")
    sys.pycache_prefix = os.environ["PYTHONPYCACHEPREFIX"] = str(prefix)
    sys.dont_write_bytecode = _original_bytecode


@pytest.fixture
def shared_files(tmp_path):
    from dan.testing import shared_files
    return shared_files(tmp_path)


@pytest.fixture
def cleanup_ports(shared_files):
    from dan.testing.worktrees import CleanupServices
    return CleanupServices(shared_files)
