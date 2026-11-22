"""A real jj commit uses the repository identity from codeteam-land's team config."""

import json
import os
from pathlib import Path
import subprocess
import sys

import pytest


ROOT = Path(__file__).resolve().parents[3]


def test_request_folder_commit_uses_repo_git_identity(tmp_path):
    repo = tmp_path / "repo"
    repo.mkdir()
    home = tmp_path / "home"
    home.mkdir()
    stub_bin = tmp_path / "bin"
    stub_bin.mkdir()
    tmutil = stub_bin / "tmutil"
    tmutil.write_text("#!/bin/sh\nexit 0\n")
    tmutil.chmod(0o755)
    env = {key: value for key, value in os.environ.items()
           if not key.startswith(("GIT_", "JJ_", "CODETEAM_", "HERDR_"))}
    env.update(HOME=str(home), XDG_CONFIG_HOME=str(home / ".config"),
               GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM="1",
               GIT_TERMINAL_PROMPT="0", LC_ALL="C",
               PATH=f"{stub_bin}:{env.get('PATH', os.defpath)}")

    def run(args, cwd=repo):
        result = subprocess.run([str(arg) for arg in args], cwd=cwd, env=env,
                                capture_output=True, text=True, timeout=30)
        assert result.returncode == 0, f"{args}: {result.stdout}\n{result.stderr}"
        return result.stdout.strip()

    run(["git", "init", "-q", "-b", "main"])
    run(["git", "config", "user.name", "Example Author"])
    run(["git", "config", "user.email", "author@example.test"])
    run(["git", "config", "commit.gpgSign", "false"])
    (repo / "app").mkdir()
    (repo / "app" / "file.txt").write_text("seed\n")
    run(["git", "add", "."])
    run(["git", "commit", "-qm", "seed"])
    run(["git", "branch", "integration"])
    manifest = tmp_path / "team.toml"
    team = tmp_path / "team"
    manifest.write_text(
        f"repo = {json.dumps(str(repo))}\n"
        f"worktree_root = {json.dumps(str(team))}\n"
        'base = "main"\nintegration = "integration"\n'
        '[[lanes]]\nname = "app"\npath = "app"\nowns = ["app"]\n'
        '[land]\nv55 = true\ncheck = ""\ngates = ""\n'
        'notify = "true"\nseed_index = false\n'
    )
    tree = Path(run([ROOT / "bin" / "codeteam-land", manifest, "wo-cut", "app", "identity"]))
    env["JJ_CONFIG"] = run([ROOT / "bin" / "codeteam-land", manifest, "jj-config"])
    (tree / "app" / "file.txt").write_text("changed\n")
    jj = Path("/opt/homebrew/bin/jj")
    run([jj, "commit", "-m", "request change"], cwd=tree)
    author = run([jj, "log", "-r", "@-", "--no-graph", "-T",
                  'author.name() ++ "|" ++ author.email()'], cwd=tree)
    assert author == "Example Author|author@example.test"


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q"]))
