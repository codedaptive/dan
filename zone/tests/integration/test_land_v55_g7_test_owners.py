"""G7 selects whole-repository lanes by their affected test owners."""
import importlib
import json
import os
import subprocess
from unittest.mock import patch

import pytest

setup = importlib.import_module("land-v55-setup")
pytestmark = pytest.mark.skipif(
    os.environ.get("CODETEAM_TEST_GROUP", "unit") != "integration",
    reason="integration group only; run with CODETEAM_TEST_GROUP=integration",
)


@pytest.mark.parametrize(
    ("affected", "expected"),
    [
        pytest.param(["tests/test_train_b.py"], {"tests training (its lane's test)"}, id="training"),
        pytest.param(["tests/test_data_a.py", "tests/test_finder_d.py"],
                     {"tests data (its lane's test)", "tests Model-Finder (its lane's test)"}, id="two-lanes"),
    ],
)
def test_g7_selects_lanes_owning_affected_tests(tmp_path, affected, expected):
    repo = tmp_path / "repo"
    repo.mkdir()
    for name in ("data_a", "train_b", "test_c", "finder_d"):
        path = repo / "tests" / f"test_{name}.py"
        path.parent.mkdir(exist_ok=True)
        path.write_text("def test_example(): pass\n")
    (repo / "source.py").write_text("value = 1\n")
    (repo / "finders").mkdir()
    (repo / "finders" / "model.py").write_text("value = 1\n")
    (repo / "tests" / "lanes.json").write_text(json.dumps({"lanes": {
        "data": ["test_data_a"], "training": ["test_train_b"],
        "testing": ["test_test_c"], "Model-Finder": ["test_finder_d"],
    }}))
    env = setup.isolated_env(tmp_path / "home")
    (tmp_path / "home").mkdir()
    subprocess.run(["git", "init", "-q", str(repo)], check=True, env=env)
    subprocess.run(["git", "-C", str(repo), "add", "-A"], check=True, env=env)
    subprocess.run(["git", "-C", str(repo), "-c", "user.email=test@example.invalid", "-c", "user.name=Test",
                    "commit", "-qm", "initial"], check=True, env=env)
    (repo / ".codegraph").mkdir()
    codegraph = tmp_path / "codegraph"
    codegraph.write_text("#!/bin/sh\nprintf '%s\\n' '" + json.dumps({"affectedTests": affected}) + "'\n")
    codegraph.chmod(0o755)
    env["CODETEAM_CODEGRAPH"] = str(codegraph)
    manifest = tmp_path / "team.toml"
    manifest.write_text(f'''repo = "{repo}"
worktree_root = "{tmp_path / 'team'}"
[land]
enabled = true
v55 = true
check = ""
test_owners = "tests/lanes.json"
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
''')
    with patch.dict(os.environ, env, clear=True):
        cl = setup.load_entry("cl_g7_test_owners", run=None, env=env, clear=True, register=True)
        team = cl.Team(manifest, create=True)
        steps = cl.g7_commands(team, repo, "HEAD", ["source.py"])
    assert {step["step"] for step in steps if step["step"].endswith("(its lane's test)")} == expected
