"""Build-queue ports for repo keys, asked of a real folder tree."""

import os

import pytest

from codeteam_job_port import job_port
from test_codeteam_job_port import TREE, make


pytestmark = pytest.mark.skipif(
    os.environ.get("CODETEAM_TEST_GROUP", "unit") != "integration",
    reason="integration group only; run with CODETEAM_TEST_GROUP=integration",
)


@pytest.mark.parametrize("key, expected", [
    pytest.param("repo zone/tests test-group=integration", "zone/tests", id="repo-zone-integration"),
    pytest.param("repo zone/tests test-group=unit only=a.py,b.py", "zone/tests", id="repo-zone-unit"),
    pytest.param("repo crates/c test-group=integration", "rust", id="repo-crate-integration"),
    pytest.param("repo v2/ test-group=unit", "v2", id="repo-v2-unit"),
])
def test_repo_job_port(tmp_path, key, expected):
    for folder, manifest in TREE.items():
        make(tmp_path, folder, manifest)
    assert job_port({"key": key, "worktree": str(tmp_path)}) == expected
