"""The ancestry predicate against a real git repository: ancestor, equal and unrelated commits."""
import os
import subprocess
import sys
from pathlib import Path

import pytest

pytestmark = pytest.mark.skipif(
    os.environ.get("CODETEAM_TEST_GROUP", "unit") != "integration",
    reason="integration group only; run with CODETEAM_TEST_GROUP=integration",
)

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "share"))
from codeteam_merged_landing import merged_landing


def test_real_git_ancestor_equal_and_unrelated(tmp_path):
    def git(*args):
        return subprocess.run(["git", *args], cwd=tmp_path, capture_output=True, text=True)

    def checked(*args):
        result = git(*args)
        assert result.returncode == 0, result.stderr
        return result.stdout.strip()

    checked("init", "-q")
    checked("config", "user.name", "Test")
    checked("config", "user.email", "test@example.invalid")
    checked("commit", "--allow-empty", "-qm", "base")
    base = checked("rev-parse", "HEAD")
    checked("commit", "--allow-empty", "-qm", "next")
    tip = checked("rev-parse", "HEAD")
    assert merged_landing(git, base, [tip]) is True
    assert merged_landing(git, tip, [tip]) is True
    assert merged_landing(git, tip, [base]) is False
