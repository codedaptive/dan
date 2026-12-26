# codechi:test zut
from pathlib import Path

import pytest

from dan.hooks.session import Session
from dan.hooks.zone_guard.wuji_fault import WujiFault
from dan.hooks.zone_guard.wuji_kind import wuji_kind
from dan.testing.hooks import hook_inputs


@pytest.mark.parametrize("git_line,record_folder,expected", [
    pytest.param(b"gitdir: ", ".", None, id="empty-gitdir"),
    pytest.param(b"\xff", ".", "fault", id="unreadable-gitdir"),
    pytest.param(b"gitdir: git-dir\n", "git-dir", ("request", "zone"), id="valid-record"),
])
def test_wuji_kind(git_line, record_folder, expected):
    ctx = Session(**hook_inputs())
    root = Path("/request")
    files = ctx.ports.files
    files.ensure_folder(root / record_folder)
    files.write(root / ".git", git_line)
    files.write(root / record_folder / "wuji-folder.json", '{"kind":"request","zone":"zone"}')
    result = wuji_kind(ctx, root)
    if expected == "fault":
        assert isinstance(result, WujiFault)
        assert result.record == root / ".git"
        assert result.why
    else:
        assert result == expected
