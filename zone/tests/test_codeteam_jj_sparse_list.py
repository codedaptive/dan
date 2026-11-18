import importlib.machinery
import importlib.util
from pathlib import Path
import subprocess
import sys

import pytest


ROOT = Path(__file__).resolve().parents[2]


@pytest.fixture
def sparse_list():
    name = "codeteam_jj_sparse_list_unit_under_test"
    loader = importlib.machinery.SourceFileLoader(name, str(ROOT / "share" / "codeteam_jj_sparse_list.py"))
    spec = importlib.util.spec_from_loader(name, loader)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    try:
        loader.exec_module(module)
    finally:
        sys.modules.pop(name, None)
    return module


class JjError(Exception):
    pass


class FakeHost:
    def __init__(self, output="", error=None):
        self.output = output
        self.error = error
        self.calls = []

    def _jj(self, args, folder, config, run):
        self.calls.append((args, folder, config, run))
        if self.error is not None:
            raise self.error
        return subprocess.CompletedProcess(args, 0, self.output, "")


@pytest.mark.parametrize("explicit_run", [True, False], ids=["explicit-run", "default-run"])
def test_sparse_list_calls_jj_with_exact_arguments(sparse_list, explicit_run):
    sparse_list.host = FakeHost()
    folder, config, run = object(), object(), object()
    if explicit_run:
        sparse_list.sparse_list(folder, config=config, run=run)
    else:
        sparse_list.sparse_list(folder, config=config)
    assert sparse_list.host.calls == [
        (["--ignore-working-copy", "sparse", "list"], folder, config, run if explicit_run else None)
    ]


@pytest.mark.parametrize("output,expected", [
    ("src\n  docs/ \n\n", ("src", "docs")),
    (".\n", (".",)),
    ("", ()),
    ("a//\n", ("a/",)),
], ids=["ordered-trimmed-nonblank", "root", "empty", "one-trailing-slash"])
def test_sparse_list_parses_paths(sparse_list, output, expected):
    sparse_list.host = FakeHost(output)
    assert sparse_list.sparse_list("folder", config="config") == expected


def test_sparse_list_propagates_jj_error_unchanged(sparse_list):
    error = JjError("failed")
    sparse_list.host = FakeHost(error=error)
    with pytest.raises(JjError) as caught:
        sparse_list.sparse_list("folder", config="config")
    assert caught.value is error
