"""codeteam_jj's missing-binary error through _git, run in a real folder: _run tells a missing program from a missing
cwd by asking the filesystem whether cwd is a folder."""

import importlib.machinery
import importlib.util
from pathlib import Path
import os
import sys

import pytest


pytestmark = pytest.mark.skipif(
    os.environ.get("CODETEAM_TEST_GROUP", "unit") != "integration",
    reason="integration group only; run with CODETEAM_TEST_GROUP=integration",
)

ROOT = Path(__file__).resolve().parents[3]
GIT = "/opt/homebrew/bin/git"


@pytest.fixture
def jj():
    # A fresh load per test, so a name another test replaced on a shared codeteam_jj never reaches these.
    name = "codeteam_jj_under_test"
    loader = importlib.machinery.SourceFileLoader(name, str(ROOT / "share" / "codeteam_jj.py"))
    module = importlib.util.module_from_spec(importlib.util.spec_from_loader(name, loader))
    sys.modules[name] = module
    try:
        loader.exec_module(module)
    finally:
        sys.modules.pop(name, None)
    return module


def test_missing_binary_becomes_jj_error(jj, tmp_path):
    def missing(argv, **kwargs):
        raise FileNotFoundError("missing")

    with pytest.raises(jj.JjError, match=f"{GIT} not found"):
        jj._git(["--version"], tmp_path, missing)
