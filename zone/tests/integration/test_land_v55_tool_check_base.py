import importlib
import os
import subprocess
import sys

import pytest

setup = importlib.import_module("land-v55-setup")
repo_setup = importlib.import_module("land-v55-repo-setup")
pytestmark = pytest.mark.skipif(os.environ.get("CODETEAM_TEST_GROUP") != "integration", reason="integration group only")


@pytest.mark.parametrize("version,old_finding,custom_rules,exit_code", [
    pytest.param("v54", True, False, 0, id="v54-old-finding"),
    pytest.param("v55", True, False, 0, id="v55-boundary-old-finding"),
    pytest.param("v54", False, False, 1, id="added-finding"),
    pytest.param("v54", False, True, 1, id="custom-rule-file"),
])
def test_tool_check_base(tmp_path, version, old_finding, custom_rules, exit_code):
    tree, manifest, env = repo_setup.tool_check_base_repo(tmp_path, version, old_finding, custom_rules)
    result = subprocess.run([sys.executable, str(setup.LAND), str(manifest), "tool-check", "tools/a.py"],
                            cwd=tree, env=env, capture_output=True, text=True, timeout=300)
    assert result.returncode == exit_code, result.stdout + result.stderr
    if exit_code:
        assert "tools/a.py:2 Reason: unused-import " in result.stdout
        assert "tool-check: REFUSED" in result.stdout
    else:
        assert "tool-check: clean" in result.stdout
