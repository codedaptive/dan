import os
import subprocess

import pytest


pytestmark = pytest.mark.skipif(
    os.environ.get("CODETEAM_TEST_GROUP", "unit") != "integration",
    reason="integration group only; run with CODETEAM_TEST_GROUP=integration",
)


@pytest.mark.parametrize("remote", [
    pytest.param(None, id="repo"),
    pytest.param("origin.git", id="repo-and-remote"),
])
def test_mr_seed_config(tmp_path, mr_sandbox, remote):
    *_, make_repo = mr_sandbox
    repo = make_repo("Test", ("a",), ("integration",), remote=remote)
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
