"""Receipt writes through the real zone guard hook."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
from types import SimpleNamespace

import pytest


HOOK = Path(__file__).resolve().parents[3] / "share/claude-hooks/zone-guard.py"


@pytest.fixture(scope="module")
def lane_tree(tmp_path_factory):
    pins = tmp_path_factory.mktemp("pinned-git")
    for folder in ("home", "xdg", "template"):
        (pins / folder).mkdir()
    git_env = {key: val for key, val in os.environ.items()
               if not key.startswith(("CODETEAM_", "CT_", "GIT_", "PYTHON", "HERDR_"))}
    git_env.update(HOME=str(pins / "home"), XDG_CONFIG_HOME=str(pins / "xdg"), GIT_CONFIG_NOSYSTEM="1",
                   GIT_TEMPLATE_DIR=str(pins / "template"),
                   GIT_AUTHOR_NAME="Test", GIT_AUTHOR_EMAIL="test@example.invalid",
                   GIT_COMMITTER_NAME="Test", GIT_COMMITTER_EMAIL="test@example.invalid")
    with tempfile.TemporaryDirectory(prefix="zone-guard-jin-", dir="/private/tmp") as temp:
        home = Path(temp).resolve()
        team = home / "devlop/team-x"
        repo = team / "workcrews/Widget/repo-Widget"
        receipt = repo / "validation/jin/receipt.json"
        receipt.parent.mkdir(parents=True)
        receipt.write_text("{}\n")
        (team / "team").mkdir()
        (team / "team/team.json").write_text(json.dumps({"lanes": {"Widget": {"path": "validation"}}}))
        manifests = {}
        for name, root_files in (("jin", '["tao.toml", "jin.toml", "validation"]'),
                                 ("no-jin", '["tao.toml", "validation"]')):
            manifest = team / f"{name}.toml"
            manifest.write_text('product = "codeteam"\n\n[land]\nroot_files = ' + root_files +
                                '\n\n[[lanes]]\nname = "Widget"\npath = "validation"\n')
            manifests[name] = manifest
        subprocess.run(["git", "init", "-q", str(repo)], cwd=home, check=True,
                       capture_output=True, env=git_env)
        yield SimpleNamespace(home=home, repo=repo, manifests=manifests)


@pytest.mark.parametrize("session,manifest,tool,path,exit_code", [
    pytest.param("lane", "jin", "Edit", "validation/jin/receipt.json", 2, id="jin-edit"),
    pytest.param("lane", "jin", "Write", "validation/jin/receipt.json", 2, id="jin-write"),
    pytest.param("lane", "jin", "Bash", "validation/jin/receipt.json", 0, id="jin-bash-ccjin"),
    pytest.param("lane", "no-jin", "Edit", "validation/jin/receipt.json", 0, id="no-jin-edit"),
    pytest.param("lane", "jin", "Edit", "VALIDATION/Jin/receipt.json", 2, id="jin-edit-mixed-case"),
    pytest.param("staff", "jin", "Edit", "validation/jin/receipt.json", 2, id="staff-jin-edit"),
    pytest.param("staff", "no-jin", "Edit", "validation/jin/receipt.json", 0, id="staff-no-jin-edit"),
])
def test_integration_zone_guard_jin_receipts(lane_tree, session, manifest, tool, path, exit_code):
    tree = lane_tree
    (tree.home / ".claude/audit/hook-events.log").unlink(missing_ok=True)
    env = {key: val for key, val in os.environ.items()
           if not key.startswith(("CODETEAM_", "CT_", "GIT_", "PYTHON", "HERDR_"))}
    env.update({"HOME": str(tree.home), "CODETEAM_HOME": str(tree.home / "devlop/codeteam"),
                "CODETEAM_MANIFEST": str(tree.manifests[manifest]),
                "CODETEAM_SESSION": "Widget" if session == "lane" else "Kong-X"})
    if session == "lane":
        env.update({"CODETEAM_ZONE": "validation", "CODETEAM_SWT": str(tree.repo)})
    tool_input = {"command": "ccjin receipts"} if tool == "Bash" else {"file_path": str(tree.repo / path)}
    payload = {"tool_name": tool, "tool_input": tool_input, "cwd": str(tree.repo)}
    result = subprocess.run([sys.executable, str(HOOK), "pretool"], input=json.dumps(payload),
                            text=True, capture_output=True, env=env, check=False)
    assert result.returncode == exit_code
    if exit_code:
        assert "ccjin" in result.stderr
        assert str(tree.repo / path) in result.stderr
    else:
        assert result.stderr == ""
