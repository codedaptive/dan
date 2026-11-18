import importlib.machinery
import importlib.util
from pathlib import Path
import subprocess
import sys

import pytest


ROOT = Path(__file__).resolve().parents[2]


@pytest.fixture
def jj():
    name = "codeteam_jj_sparse_list_under_test"
    loader = importlib.machinery.SourceFileLoader(name, str(ROOT / "share" / "codeteam_jj.py"))
    spec = importlib.util.spec_from_loader(name, loader)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    try:
        loader.exec_module(module)
    finally:
        sys.modules.pop(name, None)
    return module


@pytest.fixture
def config(tmp_path):
    path = tmp_path / "settings.toml"
    path.write_text("")
    return path


def test_sparse_list_runs_one_ignore_working_copy_command(jj, tmp_path, config):
    calls = []

    def run(argv, **kwargs):
        calls.append((argv, kwargs))
        return subprocess.CompletedProcess(argv, 0, "src\n", "")

    assert jj.sparse_list(tmp_path, config=config, run=run) == ("src",)
    assert len(calls) == 1
    argv, kwargs = calls[0]
    assert argv == ["/opt/homebrew/bin/jj", "--config", 'ui.editor="false"',
                    "--ignore-working-copy", "sparse", "list"]
    assert kwargs["cwd"] == str(tmp_path)
    assert kwargs["env"]["JJ_CONFIG"] == str(config)
    assert kwargs["capture_output"] is True
    assert kwargs["text"] is True
    assert kwargs["stdin"] == subprocess.DEVNULL


@pytest.mark.parametrize("output,expected", [
    ("src\n  docs/ \n\n", ("src", "docs")),
    (".\n", (".",)),
    ("", ()),
    ("a//\n", ("a/",)),
], ids=["ordered-trimmed-nonblank", "root", "empty", "one-trailing-slash"])
def test_sparse_list_parses_paths(jj, tmp_path, config, output, expected):
    def run(argv, **kwargs):
        return subprocess.CompletedProcess(argv, 0, output, "")

    assert jj.sparse_list(tmp_path, config=config, run=run) == expected


def test_sparse_list_nonzero_exit_raises_jj_error(jj, tmp_path, config):
    def run(argv, **kwargs):
        return subprocess.CompletedProcess(argv, 1, "", "failed")

    with pytest.raises(jj.JjError):
        jj.sparse_list(tmp_path, config=config, run=run)
