import json
import os
from pathlib import Path
import shutil
import subprocess
import sys

import pytest


pytestmark = [
    pytest.mark.skipif(os.environ.get("CODETEAM_TEST_GROUP", "unit") != "integration", reason="integration only"),
    pytest.mark.skipif(not Path("/opt/homebrew/bin/jj").is_file(), reason="jj is not installed"),
]


@pytest.mark.parametrize("json_output", [False, True], ids=["text", "json"])
def test_drain_check_real_team(jj_sandbox, jj_real_seed, real_jj_tools, tmp_path, monkeypatch, json_output):
    repo = jj_sandbox
    shutil.copytree(jj_real_seed[0] / "repo", repo, dirs_exist_ok=True)
    shutil.copytree(jj_real_seed[0] / "remote.git", tmp_path / "remote.git")
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("SSH_AUTH_SOCK", "/tmp/test-agent.sock")
    git = lambda *args: subprocess.run(["git", *args], cwd=repo, check=True, capture_output=True, text=True)
    jj = lambda *args: subprocess.run(["/opt/homebrew/bin/jj", "--no-pager", *args], cwd=repo,
                                      check=True, capture_output=True, text=True)
    git("remote", "set-url", "origin", str(tmp_path / "remote.git"))
    jj_folders, _ = real_jj_tools
    assert jj_folders.setup_repo(repo, config=tmp_path / "jj.toml", base="main")
    jj("bookmark", "create", "zone/app", "-r", "main")
    jj("git", "export")
    root = tmp_path / "team"
    land = root / "land"
    manifest = tmp_path / "team.toml"
    manifest.write_text(
        f'repo = "{repo}"\nworktree_root = "{root}"\nbase = "main"\n'
        '[land]\nv55 = true\n[[lanes]]\nname = "app"\npath = "zone"\n'
    )
    command = [sys.executable, str(Path(__file__).resolve().parents[3] / "bin/codeteam-land"),
               str(manifest), "drain-check"] + (["--json"] if json_output else [])
    clean = subprocess.run(command, cwd=repo, capture_output=True, text=True)
    assert clean.returncode == 0, clean.stderr
    assert json.loads(clean.stdout) == {"open": []} if json_output else clean.stdout == ""
    assert not land.exists()

    jj("new", "main")
    (repo / "zone/src/widget.py").write_text("VALUE = 'changed'\n")
    jj("commit", "-m", "joined zone work")
    jj("bookmark", "set", "zone/app", "-r", "@-")
    jj("git", "export")
    (land / "wo").mkdir(parents=True)
    (land / "wo/work-a.json").write_text(json.dumps({"wo": "work-a", "zone": "app"}))
    opened = subprocess.run(command, cwd=repo, capture_output=True, text=True)
    assert opened.returncode == 3, opened.stderr
    if json_output:
        items = json.loads(opened.stdout)
        assert items.keys() == {"open"}
        assert sorted((item["kind"], item["name"], item["zone"]) for item in items["open"]) == [
            ("request", "work-a", "app"), ("zone", "app", "app")
        ]
        assert all(item.keys() == {"kind", "name", "zone"} for item in items["open"])
    else:
        lines = opened.stdout.splitlines()
        assert len(lines) == 2
        assert any(line.startswith("request work-a (zone app):") for line in lines)
        assert any(line == "zone app" or line.startswith(("zone app ", "zone app:")) for line in lines)
