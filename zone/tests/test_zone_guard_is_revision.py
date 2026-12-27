# codechi:test zut
from types import SimpleNamespace

import pytest

from dan.fakes.clock import FakeClock
from dan.fakes.git import FakeGit
from dan.hooks.zone_guard.is_revision import is_revision


@pytest.mark.parametrize("word,expected", [
    pytest.param("topic", True, id="branch"),
    pytest.param("HEAD", True, id="head"),
    pytest.param("unknown", False, id="unknown"),
])
def test_is_revision(word, expected):
    git = FakeGit(FakeClock())
    git.init("/repo")
    git.commit("/repo", "base", allow_empty=True)
    git.create_branch("/repo", "topic", "HEAD")
    ctx = SimpleNamespace(ports=SimpleNamespace(guarded=git))
    assert is_revision(ctx, "/repo", word) is expected
