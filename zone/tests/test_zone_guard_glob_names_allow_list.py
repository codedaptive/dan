# codechi:test zut
import pytest

from dan.hooks.session import Session
from dan.hooks.zone_guard.glob_names_allow_list import glob_names_allow_list
from dan.testing.hooks import hook_inputs


@pytest.mark.parametrize("pattern,cwd,target,expected", [
    pytest.param("link/../team/guard*", "/workspace", "/teamroot/deep", True, id="link-parent-list"),
    pytest.param("link/../team/guard*", "/workspace", "/workspace/inside/deep", False, id="link-parent-away"),
    pytest.param("g*/../team/guard-allow.toml", "/teamroot", "/teamroot/deep", True, id="pattern-parent-list"),
    pytest.param("t*/./guard*", "/teamroot", "/teamroot/deep", True, id="pattern-dot-list"),
])
def test_glob_names_allow_list(pattern, cwd, target, expected):
    ctx = Session(**hook_inputs({"CODETEAM_SWT": "/teamroot/workcrews/AKit/repo"}))
    files = ctx.ports.files
    files.ensure_folder("/workspace")
    files.ensure_folder(target)
    files.symlink("/workspace/link", target)
    assert glob_names_allow_list(ctx, pattern, cwd) is expected
