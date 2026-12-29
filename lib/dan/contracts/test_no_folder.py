# codechi:test zit
"""A missing working folder is named in the error. The pytest runner supplies the adapters."""
import pytest

from dan.model.errors import GitError, JjError


@pytest.mark.parametrize("repo, expected", [("/repo", "no folder at /repo")])
def test_git_resolve_reports_no_folder(repo, expected, no_folder_git):
    with pytest.raises(GitError) as error:
        no_folder_git.resolve(repo)
    assert expected in str(error.value)


@pytest.mark.parametrize("folder, expected", [("/request", "no folder at /request")], indirect=["folder"])
def test_wuji_command_reports_no_folder_for_file(folder, expected, no_folder_wuji):
    with pytest.raises(JjError) as error:
        no_folder_wuji.command(["status"], folder)
    assert expected in str(error.value)
