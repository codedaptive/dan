"""Warm a fresh tree without a cargo build to clone."""
import os

import pytest


pytestmark = pytest.mark.skipif(
    os.environ.get("CODETEAM_TEST_GROUP", "unit") != "integration",
    reason="integration group only; run with CODETEAM_TEST_GROUP=integration",
)


@pytest.mark.parametrize("zone", [None, "."], ids=["unset", "dot"])
def test_warm_fresh_tree_without_cargo_target(warm_fresh_tree, zone):
    repo, result = warm_fresh_tree(zone)
    assert result.returncode == 0, result.stdout
    lines = [line for line in result.stdout.splitlines() if line.strip()]
    assert len(lines) == 1, lines
    assert lines[0].startswith("warm: nothing to clone")
    assert not (repo / "cargo-target").exists()
