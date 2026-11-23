import importlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys

import pytest

setup = importlib.import_module("land-v55-setup")
pytestmark = pytest.mark.skipif(os.environ.get("CODETEAM_TEST_GROUP") != "integration", reason="integration group only")


@pytest.mark.parametrize("version,old_finding,custom_rules,exit_code", [
    pytest.param("v54", True, False, 0, id="v54-old-finding"),
    pytest.param("v55", True, False, 0, id="v55-boundary-old-finding"),
    pytest.param("v54", False, False, 1, id="added-finding"),
    pytest.param("v54", False, True, 1, id="custom-rule-file"),
])
def test_tool_check_base(tmp_path, version, old_finding, custom_rules, exit_code):
    repo = tmp_path / "repo"
    repo.mkdir()
    tools = repo / "tools"
    tools.mkdir()
    rules = tools / "quality.toml" if custom_rules else repo / "temperare.toml"
    rules.write_text('version = 1\nowner = "test"\n[[rule]]\nid = "unused-import"\n'
                     'engine = "ruff"\ncheck = "F401"\npaths = ["**/*.py"]\nfix = "Remove import."\n')
    source = tools / "a.py"
    source.write_text("import os\n" if old_finding and version == "v54" else "VALUE = 1\n")
    setup.git_out(repo, "init", "-q", "-b", "main")
    setup.git_out(repo, "add", ".")
    setup.git_out(repo, "commit", "-qm", "initial")
    setup.git_out(repo, "branch", "integration")
    if old_finding and version == "v55":
        source.write_text("import os\n")
        setup.git_out(repo, "commit", "-qam", "zone boundary")
    base = setup.git_out(repo, "rev-parse", "HEAD")
    tree = tmp_path / "request"
    setup.git_out(repo, "worktree", "add", "-qb", "request", str(tree), base)
    source = tree / "tools" / "a.py"
    source.write_text(source.read_text() + ("VALUE = 1\n" if old_finding else "import os\n"))
    setup.git_out(tree, "commit", "-qam", "request change")
    team_root = tmp_path / "team"
    records = team_root / "land" / "wo"
    records.mkdir(parents=True)
    if version == "v55":
        (records / "request.json").write_text(json.dumps({"wo": "request", "tree": str(tree), "zone_boundary": base}))
    manifest = tmp_path / "team.toml"
    manifest.write_text(f'repo = {json.dumps(str(repo))}\nworktree_root = {json.dumps(str(team_root))}\n'
                        f'[land]\nv55 = {str(version == "v55").lower()}\n'
                        + ('check_rules = "tools/quality.toml"\n' if custom_rules else ""))
    home = tmp_path / "home"
    home.mkdir()
    env = setup.environment(home)
    tm = shutil.which("tm") or str(Path.home() / ".local" / "bin" / "tm")
    env["PATH"] = str(Path(tm).parent) + os.pathsep + env.get("PATH", os.defpath)
    result = subprocess.run([sys.executable, str(setup.LAND), str(manifest), "tool-check", "tools/a.py"],
                            cwd=tree, env=env, capture_output=True, text=True, timeout=300)
    assert result.returncode == exit_code, result.stdout + result.stderr
    if exit_code:
        reported_path = "a.py" if custom_rules else "tools/a.py"
        assert f"{reported_path}:2 Reason: unused-import " in result.stdout
        assert "tool-check: REFUSED" in result.stdout
    else:
        assert "tool-check: clean" in result.stdout
