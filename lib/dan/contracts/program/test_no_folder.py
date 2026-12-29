"""Wire the missing-folder contract to the Git and Wuji adapters over an in-memory process runner."""
from pathlib import Path

import pytest

from dan.adapters.git import GitAdapter
from dan.adapters.wuji import Wuji
from dan.fakes.clock import FakeClock
from dan.fakes.files import FakeFiles
from dan.fakes.proc import FakeProc
from dan.model.errors import ProcessError


def _invalid_folder(_call):
    raise ProcessError("[WinError 267] The directory name is invalid") from NotADirectoryError(
        267, "The directory name is invalid"
    )


@pytest.fixture
def folder(request):
    return Path(request.param)


@pytest.fixture
def no_folder_git():
    clock = FakeClock()
    files = FakeFiles(clock=clock)
    proc = FakeProc(clock)
    proc.programs["git"] = _invalid_folder
    return GitAdapter(proc, files, env={}, history=True)


@pytest.fixture
def no_folder_wuji(folder):
    clock = FakeClock()
    files = FakeFiles(clock=clock)
    files.write_text(folder, "file")
    proc = FakeProc(clock)
    proc.programs["/fake/ccwuji"] = _invalid_folder
    return Wuji(proc, files, clock, binary="/fake/ccwuji", env={}, history=True)
