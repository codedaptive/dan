"""G7 reaches lane and repository integration tests for code-read documents."""
import importlib.machinery
import importlib.util
import os
from pathlib import Path
import subprocess
import sys
from unittest.mock import patch

import pytest


pytestmark = pytest.mark.skipif(
    os.environ.get("CODETEAM_TEST_GROUP", "unit") != "integration",
    reason="integration group only; run with CODETEAM_TEST_GROUP=integration",
)
ROOT = Path(__file__).resolve().parents[3]
loader = importlib.machinery.SourceFileLoader("cl_g7_code_read_docs", str(ROOT / "bin/codeteam-land"))
cl = importlib.util.module_from_spec(importlib.util.spec_from_loader(loader.name, loader))
sys.modules[loader.name] = cl


def isolated_env(home):
    env = {key: value for key, value in os.environ.items()
           if key != "GROUP" and not key.startswith(("CODETEAM_", "HERDR_", "GIT_"))}
    env.update(HOME=str(home), GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull,
               CODETEAM_QUEUE_DIR=str(home.parent / "build-queue"))
    return env


with patch.dict(os.environ, isolated_env(ROOT / "unused-home"), clear=True):
    loader.exec_module(cl)


@pytest.fixture
def repo_and_team(tmp_path):
    repo = tmp_path / "repo"
    files = {
        "roles/zone.md": "role\n",
        "bin/codeteam": "print(1)\n",
        "bin/codeteam-land": "print(2)\n",
        "tests/runtime/test_a.py": "def test_a(): pass\n",
        "tests/integration/run-x.py": "# roles/zone.md\n",
        "zone/tests/integration/test_z.py": "def test_z(): pass\n",
        "docs/design/SPEC.md": "design\n",
    }
    for name, text in files.items():
        path = repo / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)
    home = tmp_path / "home"
    home.mkdir()
    env = isolated_env(home)
    subprocess.run(["git", "init", "-q", str(repo)], check=True, env=env)
    subprocess.run(["git", "-C", str(repo), "add", "-A"], check=True, env=env)
    subprocess.run(["git", "-C", str(repo), "-c", "user.email=test@example.invalid",
                    "-c", "user.name=Test", "commit", "-qm", "initial"], check=True, env=env)
    manifest = tmp_path / "team.toml"
    manifest.write_text(f'''repo = "{repo}"
worktree_root = "{tmp_path / 'team'}"
[land]
enabled = true
v55 = true
check = ""
rit_selector = "rit_"
[[lanes]]
name = "cli"
path = "."
owns = ["bin/codeteam", "roles", "tests/runtime"]
deps = ["zone"]
test = 'bash tests/run.sh'
[[lanes]]
name = "zone"
path = "."
owns = ["bin/codeteam-land", "zone"]
deps = []
''')
    with patch.dict(os.environ, env, clear=True):
        yield repo, cl.Team(manifest, create=True)


def test_code_read_document_reaches_full_lane_and_repository_tests(repo_and_team):
    repo, team = repo_and_team
    assert cl.g7_commands(team, repo, "HEAD", ["docs/design/SPEC.md"]) == []
    steps = cl.g7_commands(team, repo, "HEAD", ["roles/zone.md"])
    assert any(step["step"] == "tests cli (its lane's test)" for step in steps)
    assert any("tests/integration/run-x.py" in step["command"] for step in steps)


def test_unowned_code_read_document_reaches_lane_tests(tmp_path):
    repo = tmp_path / "repo"
    for name in ("roles/x.md", "docs/design/SPEC.md", "bin/codeteam"):
        path = repo / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("content\n")
    home = tmp_path / "home"
    home.mkdir()
    env = isolated_env(home)
    subprocess.run(["git", "init", "-q", str(repo)], check=True, env=env)
    subprocess.run(["git", "-C", str(repo), "add", "-A"], check=True, env=env)
    subprocess.run(["git", "-C", str(repo), "-c", "user.email=test@example.invalid",
                    "-c", "user.name=Test", "commit", "-qm", "initial"], check=True, env=env)
    manifest = tmp_path / "team.toml"
    manifest.write_text(f'''repo = "{repo}"
worktree_root = "{tmp_path / 'team'}"
[land]
enabled = true
v55 = true
check = ""
[[lanes]]
name = "cli"
path = "."
owns = ["bin/codeteam"]
deps = []
test = 'bash tests/run.sh'
''')
    with patch.dict(os.environ, env, clear=True):
        team = cl.Team(manifest, create=True)
        assert cl.g7_commands(team, repo, "HEAD", ["docs/design/SPEC.md"]) == []
        steps = cl.g7_commands(team, repo, "HEAD", ["roles/x.md"])
    lane_steps = [step["command"] for step in steps if step["step"] == "tests cli (its lane's test)"]
    assert len(lane_steps) == 1
    assert lane_steps[0].endswith(" -- sh -c 'bash tests/run.sh'\n)")
