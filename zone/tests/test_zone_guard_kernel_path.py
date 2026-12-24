# codechi:test zut
import pytest

from dan.hooks.words.kernel_path import kernel_path
from dan.testing.hooks import hook_inputs


@pytest.mark.parametrize("path,keep_last,expected", [
    pytest.param("a/link/../x", False, "/outside/x", id="relative-link-parent"),
    pytest.param("/work/a/link/../x", False, "/outside/x", id="absolute-link-parent"),
    pytest.param("a/b", False, "/work/a/b", id="plain-relative"),
    pytest.param("a/link", True, "/work/a/link", id="keep-last-link"),
    pytest.param("a/link/", True, "/outside/deep", id="keep-last-trailing-slash"),
    pytest.param("a/link/..", True, "/outside", id="keep-last-parent"),
])
def test_kernel_path(path, keep_last, expected):
    files = hook_inputs()["ports"].files
    files.ensure_folder("/work/a")
    files.ensure_folder("/outside/deep")
    files.symlink("/work/a/link", "/outside/deep")
    assert kernel_path(files, path, "/work", keep_last=keep_last) == expected
