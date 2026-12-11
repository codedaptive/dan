#!/opt/homebrew/bin/python3 -u
"""G4 runs only the requested whole-repository lane's tests."""
import importlib
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

setup = importlib.import_module("land-v55-setup")
pytestmark = [pytest.mark.skipif(
    os.environ.get("CODETEAM_TEST_GROUP", "unit") != "integration",
    reason="integration group only; run with CODETEAM_TEST_GROUP=integration",
), pytest.mark.skipif(shutil.which("ccwuji") is None, reason="ccwuji is not on PATH")]


def test_zit_runs_only_requested_whole_repo_lane(tmp_path):
    seeds = {
        "source.py": "value = 1\n",
        "finders/model.py": "value = 1\n",
        "tests/lanes.json": json.dumps({"lanes": {
            "data": ["test_data_a"], "training": ["test_train_b"],
            "testing": ["test_test_c"], "Model-Finder": ["test_finder_d"],
        }}),
        **{f"tests/test_{name}.py": "def test_example(): pass\n"
           for name in ("data_a", "train_b", "test_c", "finder_d")},
    }
    cut = setup.cut_request(
        tmp_path, seeds, ("Fixture", "fixture@local"),
        '''[land]
history = "ccwuji"
enabled = true
v55 = true
check = ""
test_owners = "tests/lanes.json"
seed_index = false
[[lanes]]
name = "data"
path = "."
test = 'echo LANE data'
[[lanes]]
name = "training"
path = "."
test = 'echo LANE training'
[[lanes]]
name = "testing"
path = "."
test = 'echo LANE testing'
[[lanes]]
name = "Model-Finder"
path = "finders"
owns = ["tests/test_finder_d.py"]
test = 'echo LANE Model-Finder'
''', "data", "bootstrap")
    result = subprocess.run([str(setup.LAND), str(cut.manifest), "zit", "data"],
                            cwd=cut.repo, env=cut.env, capture_output=True, text=True)
    assert result.returncode == 0, result.stdout + result.stderr
    assert "tests data (its lane's test)" in result.stdout, result.stdout
    for lane in ("training", "testing", "Model-Finder"):
        assert f"tests {lane} (its lane's test)" not in result.stdout, result.stdout


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q"]))
