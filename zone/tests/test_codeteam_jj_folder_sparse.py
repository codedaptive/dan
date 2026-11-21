import subprocess

from codeteam_jj_folder_sparse import jj_folder_sparse
import pytest


class NoConfigLookup(dict):
    def get(self, key, default=None):
        raise AssertionError("unexpected config lookup")

    def __contains__(self, key):
        raise AssertionError("unexpected config lookup")

    def __getitem__(self, key):
        raise AssertionError("unexpected config lookup")


@pytest.mark.parametrize("jj_kind, config", [
    pytest.param(None, NoConfigLookup(), id="no-jj-no-config-lookup"),
    pytest.param("touch", NoConfigLookup(), id="jj-file-no-config-lookup"),
    pytest.param("mkdir", {}, id="jj-folder-missing-config"),
])
def test_returns_none_without_running(tmp_path, jj_kind, config):
    if jj_kind:
        getattr(tmp_path / ".jj", jj_kind)()
    calls = []

    def run(argv, **kwargs):
        calls.append(argv)
        return subprocess.CompletedProcess(argv, 0, "", "")

    assert jj_folder_sparse(tmp_path, config, run=run) is None
    assert calls == []
