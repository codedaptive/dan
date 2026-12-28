# codechi:test zut
from pathlib import Path

import pytest

from dan.adapters.git import GitAdapter
from dan.adapters.wuji import Wuji
from dan.fakes.clock import FakeClock
from dan.fakes.files import FakeFiles
from dan.fakes.proc import FakeProc
from dan.model.errors import GitError, JjError, ProcessError


def _invalid_folder(_call):
    raise ProcessError("[WinError 267] The directory name is invalid") from NotADirectoryError(
        267, "The directory name is invalid"
    )


@pytest.mark.parametrize("repo, expected", [("/repo", "no folder at /repo")])
def test_git_resolve_reports_no_folder(repo, expected):
    clock = FakeClock()
    files = FakeFiles(clock=clock)
    proc = FakeProc(clock)
    proc.programs["git"] = _invalid_folder
    git = GitAdapter(proc, files, env={}, history=True)

    with pytest.raises(GitError) as error:
        git.resolve(repo)
    assert expected in str(error.value)


@pytest.mark.parametrize("folder, expected", [(Path("/request"), "no folder at /request")])
def test_wuji_command_reports_no_folder_for_file(folder, expected):
    clock = FakeClock()
    files = FakeFiles(clock=clock)
    files.write_text(folder, "file")
    proc = FakeProc(clock)
    proc.programs["/fake/ccwuji"] = _invalid_folder
    wuji = Wuji(proc, files, clock, binary="/fake/ccwuji", env={}, history=True)

    with pytest.raises(JjError) as error:
        wuji.command(["status"], folder)
    assert expected in str(error.value)
