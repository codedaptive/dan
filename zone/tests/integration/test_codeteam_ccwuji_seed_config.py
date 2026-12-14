"""The actual test seed disables maintenance in both the local and bare repositories."""
import json
import os
import subprocess
from shutil import which

import pytest
from dan.contracts.program.wuji import installed_wuji

pytestmark = pytest.mark.skipif(
    os.environ.get("CODETEAM_TEST_GROUP", "unit") != "integration",
    reason="integration group only; run with CODETEAM_TEST_GROUP=integration",
)


@pytest.mark.parametrize("remote", [
    pytest.param(None, id="repo"),
    pytest.param("origin.git", id="repo-and-remote"),
])
def test_ccwuji_seed_config(tmp_path, ccwuji_sandbox, remote):
    *_, make_repo = ccwuji_sandbox
    repo = make_repo("Test", ("a",), ("integration",), remote=remote)
    wuji = installed_wuji(which("ccwuji"))
    assert wuji.initialize(repo, "main", "integration", {"a": ["a"]})["outcome"] == "written"
    config = json.loads((repo / ".git" / "wuji" / "config.json").read_text())
    assert config["evidence"] == {"land": ["approval"],
                                  "publish": ["ccjin-proven|g7-passed|comments-only|g7-no-new-failure"],
                                  "hotfix": ["hotfix-tested"]}
    git_dirs = [repo / ".git"]
    if remote:
        git_dirs.append(tmp_path / remote)
    for git_dir in git_dirs:
        for key, expected in (("maintenance.auto", "false"), ("gc.auto", "0")):
            result = subprocess.run(
                ["git", f"--git-dir={git_dir}", "config", "--get", key],
                check=False, capture_output=True, text=True,
            )
            assert result.stdout.strip() == expected, f"{git_dir}: {key}"
