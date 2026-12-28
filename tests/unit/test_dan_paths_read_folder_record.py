# codechi:test zut
import errno
from pathlib import Path

import pytest

from dan.fakes.clock import FakeClock
from dan.fakes.files import FakeFiles
from dan.model.errors import WujiRecordFault
from dan.paths.read_folder_record import read_folder_record
from dan.paths.wuji_folder_record import WujiFolderRecord


@pytest.mark.parametrize("git, record, read_error, expected", [
    pytest.param(None, None, None, None, id="no-git"),
    pytest.param("directory", None, None, None, id="git-directory"),
    pytest.param("ref: something\n", None, None, None, id="no-gitdir-line"),
    pytest.param("gitdir: \n", None, None, None, id="empty-gitdir"),
    pytest.param("gitdir: /repo/gitdir\n", None, None, None, id="record-absent"),
    pytest.param("gitdir: /repo/gitdir\n", '{}', FileNotFoundError(errno.ENOENT, "gone"),
                 None, id="record-vanished-enoent"),
    pytest.param("gitdir: /repo/gitdir\n", '{}', NotADirectoryError(errno.ENOTDIR, "gone"),
                 None, id="record-vanished-enotdir"),
    pytest.param("gitdir: /repo/gitdir\n", '{"kind": "request", "zone": "shared"}', None,
                 (Path("/repo/gitdir/wuji-folder.json"),
                  WujiFolderRecord(kind="request", zone="shared", work_order_paths=(), needed_paths=())),
                 id="valid-record"),
])
def test_read_folder_record(git, record, read_error, expected, monkeypatch):
    folder = Path("/work/w")
    record_path = Path("/repo/gitdir/wuji-folder.json")
    files = FakeFiles(folder, clock=FakeClock(100))
    if git == "directory":
        files.ensure_folder(folder / ".git")
    elif git is not None:
        files.write_text(folder / ".git", git)
    if record is not None:
        files.ensure_folder(record_path.parent)
        files.write_text(record_path, record)
    files.write_text(folder / "wuji-folder.json", '{"kind": "request", "zone": "shared"}')
    if read_error is not None:
        original = files.read_text

        def fail_read(path):
            if path == record_path:
                raise read_error
            return original(path)

        monkeypatch.setattr(files, "read_text", fail_read)

    assert read_folder_record(files, folder) == expected


@pytest.mark.parametrize("record, read_error, expected", [
    pytest.param(None, "git", Path("/work/w/.git"), id="unreadable-git"),
    pytest.param('{}', "record", Path("/repo/gitdir/wuji-folder.json"), id="unreadable-record"),
    pytest.param(None, "directory", Path("/repo/gitdir/wuji-folder.json"), id="record-directory"),
    pytest.param('[]', None, Path("/repo/gitdir/wuji-folder.json"), id="malformed-array"),
    pytest.param('{"kind": "other", "zone": "z"}', None,
                 Path("/repo/gitdir/wuji-folder.json"), id="malformed-kind"),
])
def test_read_folder_record_fault(record, read_error, expected, monkeypatch):
    folder = Path("/work/w")
    record_path = Path("/repo/gitdir/wuji-folder.json")
    files = FakeFiles(folder, clock=FakeClock(100))
    files.write_text(folder / ".git", "gitdir: /repo/gitdir\n")
    if read_error == "directory":
        files.ensure_folder(record_path)
    elif record is not None:
        files.ensure_folder(record_path.parent)
        files.write_text(record_path, record)
    if read_error in ("git", "record"):
        original = files.read_text
        error_path = folder / ".git" if read_error == "git" else record_path

        def fail_read(path):
            if path == error_path:
                raise PermissionError(errno.EACCES, "Permission denied", str(path))
            return original(path)

        monkeypatch.setattr(files, "read_text", fail_read)

    with pytest.raises(WujiRecordFault) as excinfo:
        read_folder_record(files, folder)

    assert excinfo.value.path == expected
