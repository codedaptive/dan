# codechi:test zit
import pytest

from zone_guard_orc_git_fixtures import pretool_untracked


@pytest.mark.parametrize("command,path,ignored,exit_code,token", [
    pytest.param("git add private", "private/file", False, 2, "git add on `private`", id="untracked-private-directory"),
    pytest.param("git add private/file", "private/file", False, 2, "git add on `private/file`", id="untracked-private-file"),
    pytest.param("git add keep", "keep/secret/file", False, 2, "git add on `keep`", id="untracked-protected-descendant"),
    pytest.param("git add -f .", "private/file", True, 2, "git add on `.`", id="force-ignored-private"),
    pytest.param("git add .", "private/file", True, 0, None, id="skip-ignored-private"),
])
def test_pretool_whole_lane_untracked(run_hook, tmp_path, command, path, ignored, exit_code, token):
    result = pretool_untracked(run_hook, tmp_path, command, path, ignored)
    assert result.returncode == exit_code, result.stderr
    if token:
        assert token in result.stderr
        assert "orchestrator_owns" in result.stderr
    else:
        assert result.stderr == ""
