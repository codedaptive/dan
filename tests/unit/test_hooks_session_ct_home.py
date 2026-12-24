# codechi:test zut
from pathlib import Path
from types import SimpleNamespace

import pytest

from dan.hooks.session import Session
from dan.hooks.zone_guard.in_repository import in_repository
from dan.paths.env_name import env_name


@pytest.fixture
def session():
    def make(home):
        files = SimpleNamespace(expand_home=lambda path, home: str(path), realpath=lambda path: str(path))
        env = {"HOME": "/home/u"}
        if home is not None:
            env[env_name("CODETEAM_HOME")] = home
        return Session(SimpleNamespace(files=files), env, root=None, cwd=None, python=None,
                       parent_pid=None, stdin=None, stdout=None, stderr=None)
    return make


@pytest.mark.parametrize("home,expected", [
    pytest.param(None, Path("/home/u/devlop/codeteam"), id="unset"),
    pytest.param("", Path("/home/u/devlop/codeteam"), id="empty"),
    pytest.param("   ", Path("/home/u/devlop/codeteam"), id="whitespace"),
    pytest.param("/opt/ct", Path("/opt/ct"), id="explicit"),
])
def test_ct_home(session, home, expected):
    assert session(home).CT_HOME == expected


@pytest.mark.parametrize("path,expected", [
    pytest.param("/home/u/devlop/codeteam/bin/x", True, id="production"),
    pytest.param("/home/u/devlop/CODETEAM/bin/x", True, id="case-folded"),
])
def test_in_repository_production(session, path, expected):
    assert in_repository(session("/opt/ct"), path) is expected
