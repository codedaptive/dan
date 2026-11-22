"""Warm a fresh tree without a cargo build to clone."""
import os
import subprocess

import pytest


pytestmark = pytest.mark.skipif(
    os.environ.get("CODETEAM_TEST_GROUP", "unit") != "integration",
    reason="integration group only; run with CODETEAM_TEST_GROUP=integration",
)


@pytest.mark.parametrize("zone", [None, "."], ids=["unset", "dot"])
def test_warm_fresh_tree_without_cargo_target(root, tmp_path, zone):
    repo = tmp_path / "lane" / "fresh"
    repo.mkdir(parents=True)
    excluded = {
        "MAKEFILES", "MAKEFLAGS", "MAKELEVEL", "ZONE", "CODETEAM_ZONE", "WARM_BUILD",
        "WARM_DIRS", "WARM_FROM", "CODETEAM_EXCHANGE", "EXCHANGE", "CODETEAM_SWT",
    }
    env = {key: value for key, value in os.environ.items()
           if key not in excluded and not key.startswith("GIT_")}
    env.update(
        GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull,
        GIT_AUTHOR_NAME="test", GIT_AUTHOR_EMAIL="test@example.invalid",
        GIT_COMMITTER_NAME="test", GIT_COMMITTER_EMAIL="test@example.invalid",
        CODETEAM_SWT=str(tmp_path / "missing"), CODETEAM_HOME=str(root),
        ZONE_TOOL=str(root / "bin" / "zone-tool"), MAKEFILES=str(root / "zone" / "zone.mk"),
    )
    if zone is not None:
        env["CODETEAM_ZONE"] = zone
    for args in (["init", "-q"], ["commit", "--allow-empty", "-qm", "initial"]):
        subprocess.run(["git", *args], cwd=repo, env=env, check=True, capture_output=True, text=True)

    result = subprocess.run(["make", "--no-print-directory", "warm"], cwd=repo, env=env,
                            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    assert result.returncode == 0, result.stdout
    lines = [line for line in result.stdout.splitlines() if line.strip()]
    assert len(lines) == 1, lines
    assert lines[0].startswith("warm: nothing to clone")
    assert not (repo / "cargo-target").exists()
