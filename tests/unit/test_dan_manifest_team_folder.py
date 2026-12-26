# codechi:test zut
from pathlib import Path

import pytest

from dan.fakes.clock import FakeClock
from dan.fakes.files import FakeFiles
from dan.manifest.team_folder import team_folder


@pytest.mark.parametrize("manifest_path,team,expected", [
    pytest.param("/srv/teams/dan.toml", {}, "/home/user/devlop/team-dan", id="default"),
    pytest.param("/srv/teams/dan.toml", {"worktree_root": "~/custom"}, "/home/user/custom", id="home"),
    pytest.param("/srv/teams/dan.toml", {"worktree_root": "/srv/x"}, "/srv/x", id="absolute"),
    pytest.param("/srv/teams/dan.toml", {"worktree_root": "team/x"}, "/srv/teams/team/x", id="relative"),
    pytest.param("/home/user/links/alias.toml", {"worktree_root": "team/x"},
                 "/srv/teams/team/x", id="symlink-relative"),
    pytest.param("/home/user/links/alias.toml", {}, "/home/user/devlop/team-dan", id="symlink-default"),
])
def test_team_folder(manifest_path, team, expected):
    files = FakeFiles("/srv/teams", "/home/user/links", clock=FakeClock(), home=Path("/home/user"))
    files.write_text("/srv/teams/dan.toml", "")
    files.symlink("/home/user/links/alias.toml", "/srv/teams/dan.toml")
    assert team_folder(files, team, manifest_path) == expected
