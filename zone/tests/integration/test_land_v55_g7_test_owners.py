"""G7 selects whole-repository lanes by their affected test owners."""
import importlib
import json
import os
import shlex
import shutil
import subprocess
from unittest.mock import patch

import pytest

setup = importlib.import_module("land-v55-setup")
pytestmark = pytest.mark.skipif(
    os.environ.get("CODETEAM_TEST_GROUP", "unit") != "integration",
    reason="integration group only; run with CODETEAM_TEST_GROUP=integration",
)


LANES = {
    "data": ["test_data_a"], "training": ["test_train_b"],
    "testing": ["test_test_c"], "Model-Finder": ["test_finder_d"],
}


@pytest.mark.parametrize(
    ("paths", "lanes", "affected", "expected", "folder_is_repo"),
    [
        pytest.param(["source.py"], LANES, ["tests/test_train_b.py"],
                     {"tests training (its lane's test)"}, True, id="training"),
        pytest.param(["source.py"], LANES, ["tests/test_data_a.py", "tests/test_finder_d.py"],
                     {"tests data (its lane's test)", "tests Model-Finder (its lane's test)"}, True, id="two-lanes"),
        pytest.param(["roles/x.md"], LANES, ["tests/test_train_b.py"],
                     {"tests data (its lane's test)", "tests training (its lane's test)",
                      "tests testing (its lane's test)", "tests Model-Finder (its lane's test)"}, True, id="code-read-doc"),
        pytest.param(["source.py"], {**LANES, "testing": ["test_test_c", "test_train_b"]},
                     ["tests/test_train_b.py"],
                     {"tests training (its lane's test)", "tests testing (its lane's test)"}, True, id="map-tie"),
        pytest.param(["source.py"], {**LANES, "testing": ["test"], "data": ["test_data_a", "lab/check.test.ts"]},
                     ["lab/check.test.ts"], {"tests data (its lane's test)"}, True, id="dotted-stem"),
        pytest.param(["source.py"], LANES, ["tests/test_train_b.py"],
                     {"tests training (its lane's test)"}, False, id="repo-index"),
        pytest.param(["tests/conftest.py", "tests/test_train_b.py"], LANES, ["tests/test_train_b.py"],
                     {"tests data (its lane's test)", "tests training (its lane's test)",
                      "tests testing (its lane's test)"}, True, id="tied-fallback"),
    ],
)
def test_g7_selects_lanes_owning_affected_tests(tmp_path, paths, lanes, affected, expected, folder_is_repo):
    repo = tmp_path / "repo"
    repo.mkdir()
    for name in ("data_a", "train_b", "test_c", "finder_d"):
        path = repo / "tests" / f"test_{name}.py"
        path.parent.mkdir(exist_ok=True)
        path.write_text("def test_example(): pass\n")
    (repo / "tests" / "conftest.py").write_text("# shared setup\n")
    (repo / "source.py").write_text("value = 1\n")
    (repo / "finders").mkdir()
    (repo / "finders" / "model.py").write_text("value = 1\n")
    (repo / "roles").mkdir()
    (repo / "roles" / "x.md").write_text("role\n")
    (repo / "tests" / "lanes.json").write_text(json.dumps({"lanes": lanes}))
    env = setup.isolated_env(tmp_path / "home")
    (tmp_path / "home").mkdir()
    subprocess.run(["git", "init", "-q", str(repo)], check=True, env=env)
    subprocess.run(["git", "-C", str(repo), "add", "-A"], check=True, env=env)
    subprocess.run(["git", "-C", str(repo), "-c", "user.email=test@example.invalid", "-c", "user.name=Test",
                    "commit", "-qm", "initial"], check=True, env=env)
    (repo / ".codegraph").mkdir()
    (repo / ".codegraph" / "codegraph.db").touch()
    folder = repo if folder_is_repo else tmp_path / "integration"
    if not folder_is_repo:
        shutil.copytree(repo, folder, ignore=shutil.ignore_patterns(".codegraph", ".git"))
    codegraph = tmp_path / "codegraph"
    codegraph.write_text("#!/bin/sh\n"
                         f"[ \"$2\" = -p ] && [ \"$3\" = {shlex.quote(str(repo))} ] || exit 1\n"
                         "printf '%s\\n' '" + json.dumps({"affectedTests": affected}) + "'\n")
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
        steps = cl.g7_commands(team, folder, "HEAD", paths)
    assert {step["step"] for step in steps if step["step"].endswith("(its lane's test)")} == expected


@pytest.mark.parametrize("owners, index, message", [
    pytest.param(True, False, "G7 test owners: no CodeGraph index in {root}, zones by path reach", id="no-index"),
    pytest.param(True, True, "G7 test owners: codegraph not installed, zones by path reach", id="no-cli"),
    pytest.param(False, False, "", id="owners-unset"),
])
def test_g7_owner_zones_fail_soft(tmp_path, monkeypatch, capsys, owners, index, message):
    cl = setup.land_module(monkeypatch, tmp_path, "cl_g7_owner_fail_soft")
    repo = tmp_path / "repo"
    repo.mkdir()
    folder = tmp_path / "integration"
    folder.mkdir()
    (repo / "source.py").write_text("value = 1\n")
    if index:
        (repo / ".codegraph").mkdir()
        (repo / ".codegraph" / "codegraph.db").touch()
    monkeypatch.setattr(cl, "CG", "missing-codegraph-for-test")
    manifest = tmp_path / "team.toml"
    manifest.write_text(f'repo = "{repo}"\nworktree_root = "{tmp_path / "team"}"\n'
                        f'[land]\nseed_index = false\n' + ('test_owners = "owners.json"\n' if owners else ''))
    team = cl.Team(manifest)
    assert cl.g7_owner_zones(team, folder, ["source.py"]) is None
    assert capsys.readouterr().out == (message.format(root=repo) + "\n" if message else "")
