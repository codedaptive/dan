import importlib
from pathlib import Path
import subprocess

import pytest


ROOT = Path(__file__).resolve().parents[2]


@pytest.fixture
def folder_sparse(monkeypatch):
    monkeypatch.syspath_prepend(str(ROOT / "share"))
    return importlib.import_module("codeteam_jj_folder_sparse")


@pytest.mark.parametrize("jj_kind", ["absent", "file"])
def test_non_jj_folder_does_not_look_up_config_or_run(folder_sparse, tmp_path, jj_kind):
    if jj_kind == "file":
        (tmp_path / ".jj").touch()

    class NoConfigLookup(dict):
        def get(self, key, default=None):
            raise AssertionError("unexpected config lookup")

        def __contains__(self, key):
            raise AssertionError("unexpected config lookup")

        def __getitem__(self, key):
            raise AssertionError("unexpected config lookup")

    calls = []

    def run(argv, **kwargs):
        calls.append(argv)
        return subprocess.CompletedProcess(argv, 0, "", "")

    assert folder_sparse.jj_folder_sparse(tmp_path, NoConfigLookup(), run=run) is None
    assert calls == []


def test_jj_folder_missing_config_returns_none_without_running(folder_sparse, tmp_path):
    (tmp_path / ".jj").mkdir()
    calls = []

    def run(argv, **kwargs):
        calls.append(argv)
        return subprocess.CompletedProcess(argv, 0, "", "")

    assert folder_sparse.jj_folder_sparse(tmp_path, {}, run=run) is None
    assert calls == []
