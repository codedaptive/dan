# codechi:test zut
from pathlib import Path

import pytest

from dan.fakes.clock import FakeClock
from dan.fakes.files import FakeFiles
from dan.model.errors import WujiRecordFault
from dan.paths.record_path import record_path


@pytest.mark.parametrize("content, git_folder, expected", [
    pytest.param("gitdir: /repo/.git/worktrees/w\n", False,
                 Path("/repo/.git/worktrees/w/wuji-folder.json"), id="gitdir-absolute"),
    pytest.param("gitdir: ../repo/.git/worktrees/w\n", False,
                 Path("/work/w/../repo/.git/worktrees/w/wuji-folder.json"), id="gitdir-relative"),
    pytest.param("gitdir: /repo/.git/worktrees/w\r\n", False,
                 Path("/repo/.git/worktrees/w/wuji-folder.json"), id="crlf"),
    pytest.param("gitdir: /repo/.git/worktrees/w\nextra: line\n", False,
                 Path("/repo/.git/worktrees/w/wuji-folder.json"), id="gitdir-first-line"),
    pytest.param("gitdir: /repo/.git/worktrees/w\n", False, None, id="record-missing"),
    pytest.param("gitdir: \n", False, None, id="gitdir-empty"),
    pytest.param(None, False, None, id="no-git"),
    pytest.param(None, True, None, id="git-folder"),
    pytest.param("ref: something\n", False, None, id="not-gitdir-line"),
])
def test_record_path(content, git_folder, expected):
    folder = Path("/work/w")
    files = FakeFiles(folder, clock=FakeClock(100))
    if git_folder:
        files.ensure_folder(folder / ".git")
    elif content is not None:
        files.write_text(folder / ".git", content)
    if expected is not None:
        files.ensure_folder(expected.parent)
        files.write_text(expected, "{}")
    if content == "gitdir: \n":
        files.write_text(folder / "wuji-folder.json", "{}")

    assert record_path(files, folder) == expected


@pytest.mark.parametrize("content, read_error, read_only, expected", [
    pytest.param(b"\xff\xfe", None, None, Path("/work/w/.git"), id="undecodable"),
    pytest.param(b"gitdir: /repo/.git/worktrees/w\n", PermissionError(13, "Permission denied", "/work/w/.git"), None,
                 Path("/work/w/.git"), id="read-error"),
    pytest.param(b"gitdir: /repo/.git/worktrees/w\n", FileNotFoundError(2, "No such file or directory", "/work/w/.git"),
                 None, Path("/work/w/.git"), id="git-vanished"),
    pytest.param(b"gitdir: /repo/.git/worktrees/w\n", None, Path("/repo/.git/worktrees/w"),
                 Path("/repo/.git/worktrees/w/wuji-folder.json"), id="record-unsearchable"),
    pytest.param(None, None, Path("/work/w"), Path("/work/w/.git"), id="git-unsearchable"),
])
def test_record_path_unreadable(content, read_error, read_only, expected, monkeypatch):
    folder = Path("/work/w")
    files = FakeFiles(folder, clock=FakeClock(100))
    if content is not None:
        files.write(folder / ".git", content)
    if read_only is not None:
        files.ensure_folder(read_only)
        files.read_only.add(read_only)
    if read_error is not None:
        def fail_read(path):
            raise read_error

        monkeypatch.setattr(files, "read_text", fail_read)

    with pytest.raises(WujiRecordFault) as excinfo:
        record_path(files, folder)

    assert excinfo.value.path == expected
