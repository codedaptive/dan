# codechi:test zut
import pytest

from dan.manifest.team_root import team_root_real


@pytest.mark.parametrize("team,stem,expand_error,realpath_error,expected", [
    pytest.param({"worktree_root": "~/custom"}, "alpha", None, None, "/home/u/custom", id="given-root"),
    pytest.param({}, "alpha", None, None, "/home/u/devlop/team-alpha", id="default-root"),
    pytest.param({"worktree_root": ""}, "beta", None, None, "/home/u/devlop/team-beta", id="empty-root"),
    pytest.param({"worktree_root": "~/linked"}, "alpha", None, None, "/srv/actual", id="symlink"),
    pytest.param({}, "alpha", OSError, None, None, id="expand-oserror"),
    pytest.param({}, "alpha", ValueError, None, None, id="expand-valueerror"),
    pytest.param({}, "alpha", TypeError, None, None, id="expand-typeerror"),
    pytest.param({}, "alpha", RuntimeError, None, None, id="expand-runtimeerror"),
    pytest.param({}, "alpha", None, OSError, None, id="realpath-oserror"),
    pytest.param({"worktree_root": "relative/root"}, "alpha", None, None, None, id="relative-result"),
])
def test_team_root_real(team, stem, expand_error, realpath_error, expected):
    def expand(path):
        if expand_error:
            raise expand_error("expand failed")
        return path.replace("~", "/home/u", 1) if path.startswith("~") else path

    def realpath(path):
        if realpath_error:
            raise realpath_error("realpath failed")
        return {"/home/u/linked": "/srv/actual"}.get(path, path)

    assert team_root_real(team, stem, expand, realpath) == expected
