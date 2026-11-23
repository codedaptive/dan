import os
from pathlib import Path
import subprocess

import pytest

from codeteam_own_files import codeteam_own_files


pytestmark = [
    pytest.mark.skipif(os.environ.get("CODETEAM_TEST_GROUP", "unit") != "integration",
                       reason="integration group only"),
    pytest.mark.skipif(not Path("/opt/homebrew/bin/jj").is_file(), reason="jj is not installed"),
]


def test_codeteam_own_files_real_jj(tmp_path, monkeypatch):
    for key in list(os.environ):
        if key.startswith(("GIT_", "JJ_")):
            monkeypatch.delenv(key)
    config = tmp_path / "jj.toml"
    config.write_text('[user]\nname = "Test User"\nemail = "test@example.invalid"\n')
    monkeypatch.setenv("JJ_CONFIG", str(config))
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "config"))
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", str(tmp_path / "gitconfig"))
    monkeypatch.setenv("GIT_CONFIG_NOSYSTEM", "1")
    monkeypatch.setenv("PATH", "/opt/homebrew/bin:" + os.environ.get("PATH", ""))
    tree = tmp_path / "repo"
    tree.mkdir()

    def jj(*args):
        result = subprocess.run(["jj", "--no-pager", *args], cwd=tree,
                                capture_output=True, text=True, stdin=subprocess.DEVNULL,
                                timeout=30, check=True)
        return result.stdout.strip()

    jj("git", "init", ".")
    jj("describe", "-m", "base")
    jj("bookmark", "create", "zone/shared", "-r", "@")
    base = jj("log", "--no-graph", "-r", "@", "-T", "commit_id")
    jj("new", base)
    (tree / "own.txt").write_text("own\n")
    own = jj("log", "--no-graph", "-r", "@", "-T", "commit_id")
    jj("new", base)
    (tree / "partner.txt").write_text("partner\n")
    partner = jj("log", "--no-graph", "-r", "@", "-T", "commit_id")
    jj("new", own, partner)
    (tree / "edited.txt").write_text("edited\n")

    record = {"bookmark": "zone/shared", "merge_parents": [base, partner]}
    assert codeteam_own_files(tree, record, timeout=30) == ["edited.txt", "own.txt"]
