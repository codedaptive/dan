# codechi:test zut
import pytest

from dan.landing.land_files import INTEGRATION_FOLDER as LAND_FOLDER
from dan.manifest.integration_folder_path import integration_folder_path
from dan.model.integration_folder import INTEGRATION_FOLDER


@pytest.mark.parametrize("team,stem,expected", [
    pytest.param({}, "alpha", "~/devlop/team-alpha/jj-integration", id="default-root"),
    pytest.param({"worktree_root": "/srv/teams/x"}, "alpha", "/srv/teams/x/jj-integration", id="explicit-root"),
    pytest.param({"worktree_root": ""}, "beta", "~/devlop/team-beta/jj-integration", id="empty-root"),
    pytest.param({"worktree_root": "/srv/teams/x/"}, "alpha", "/srv/teams/x/jj-integration", id="trailing-slash"),
    pytest.param({"worktree_root": "~/custom"}, "alpha", "~/custom/jj-integration", id="tilde-unexpanded"),
])
def test_integration_folder_path(team, stem, expected):
    assert integration_folder_path(team, stem) == expected


def test_integration_folder_constant_matches_landing():
    assert INTEGRATION_FOLDER == LAND_FOLDER == "jj-integration"
