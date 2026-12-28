# codechi:test zut
from pathlib import Path

import pytest

from dan.hooks.session import Session
from dan.hooks.zone_guard.wuji_fault import WujiFault
from dan.hooks.zone_guard.wuji_kind import wuji_kind
from dan.testing.hooks import hook_inputs


@pytest.mark.parametrize("git_line,record_folder,record_written,expected,fault_path", [
    pytest.param(b"gitdir: ", ".", True, None, None, id="empty-gitdir"),
    pytest.param(b"\xff", ".", True, "fault", Path("/request/.git"), id="unreadable-gitdir"),
    pytest.param(b"gitdir: git-dir\n", "git-dir", True, ("request", "zone"), None, id="valid-record"),
    pytest.param(b"gitdir: git-dir\n", "git-dir", False, "fault", Path("/request/git-dir/wuji-folder.json"),
                 id="record-unsearchable"),
])
def test_wuji_kind(git_line, record_folder, record_written, expected, fault_path):
    ctx = Session(**hook_inputs())
    root = Path("/request")
    files = ctx.ports.files
    files.ensure_folder(root / record_folder)
    files.write(root / ".git", git_line)
    if record_written:
        files.write(root / record_folder / "wuji-folder.json", '{"kind":"request","zone":"zone"}')
    else:
        files.read_only.add(root / record_folder)
    result = wuji_kind(ctx, root)
    if expected == "fault":
        assert isinstance(result, WujiFault)
        assert result.record == fault_path
        assert result.why
    else:
        assert result == expected
