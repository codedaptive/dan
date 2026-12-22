import pytest

from dan.adapters.files import LocalFiles
from dan.fakes.wuji import FakeWuji


@pytest.fixture
def config_history(history):
    w, repo, _ = history
    if isinstance(w, FakeWuji) and w.git is None:
        pytest.skip("the in-memory fake keeps no config file to read back")
    return w, repo, w.git.filesystem if isinstance(w, FakeWuji) else LocalFiles()
