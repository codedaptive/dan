"""Integration test: land's loaded_test_files finds the files share/codeteam_jj.py loads at import."""

import importlib.util
import os
import subprocess
from pathlib import Path
from types import SimpleNamespace

import pytest


pytestmark = [
    pytest.mark.skipif(
        os.environ.get("CODETEAM_TEST_GROUP", "unit") != "integration",
        reason="integration group only; run with CODETEAM_TEST_GROUP=integration",
    ),
]

REPO = Path(__file__).resolve().parents[3]


def test_conftest_loads_reach_codeteam_jj_pieces():
    spec = importlib.util.spec_from_file_location("loaded_test_files", REPO / "bin" / "land_v55" / "loaded_test_files.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    module.host = SimpleNamespace(subprocess=subprocess)
    files = subprocess.run(["git", "ls-tree", "-r", "--name-only", "HEAD"], cwd=REPO, capture_output=True,
                           text=True, check=True).stdout.split()
    loaded = module.loaded_test_files(SimpleNamespace(repo=REPO), "HEAD", ["zone/tests/integration/conftest.py"], files)
    for expected in ("share/codeteam_jj_manifest.py", "share/codeteam_jj_zone_move.py",
                     "share/codeteam_jj_write_config.py", "share/codeteam_jj_join.py"):
        assert expected in loaded
