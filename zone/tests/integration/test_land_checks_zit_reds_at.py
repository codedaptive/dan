# codechi:test zit
import json
import os
import shlex
import subprocess
import sys
import tempfile
from pathlib import Path

from dan.landing.checks.zit_reds_at import zit_reds_at
from dan.program.landing import open_landing


def test_zit_reds_at_tree_is_not_registered(tmp_path, monkeypatch):
    for key in tuple(os.environ):
        if key.startswith(("GIT_", "CODETEAM_")):
            monkeypatch.delenv(key)
    for key, value in {
        "GIT_AUTHOR_NAME": "Test", "GIT_AUTHOR_EMAIL": "test@example.invalid",
        "GIT_COMMITTER_NAME": "Test", "GIT_COMMITTER_EMAIL": "test@example.invalid",
        "GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": os.devnull,
        "GIT_SSH_COMMAND": "",
    }.items():
        monkeypatch.setenv(key, value)
    monkeypatch.setenv("PATH", os.environ["PATH"])
    scratch = tmp_path / "tmp"
    scratch.mkdir()
    monkeypatch.setenv("TMPDIR", str(scratch))
    monkeypatch.setattr(tempfile, "tempdir", None)
    repo = tmp_path / "repo"
    (repo / "app/tests").mkdir(parents=True)
    (repo / "app/tests/test_x.py").write_text("def test_a(): pass\n")
    for args in (("init", "-b", "main"), ("add", "."), ("commit", "-m", "base")):
        subprocess.run(["git", *args], cwd=repo, check=True, capture_output=True, text=True)
    head = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=repo, text=True).strip()
    observed = tmp_path / "observed.jsonl"
    script = tmp_path / "check.py"
    script.write_text(
        f"#!{sys.executable}\n"
        "import json, os, pathlib, subprocess\n"
        f"with pathlib.Path({str(observed)!r}).open('a') as output:\n"
        "    output.write(json.dumps({'cwd': os.getcwd(), "
        f"'worktrees': subprocess.check_output(['git', '-C', {str(repo)!r}, "
        "'worktree', 'list', '--porcelain'], text=True)}) + '\\n')\n"
    )
    script.chmod(0o755)
    manifest = tmp_path / "team.toml"
    manifest.write_text(
        f"repo = {json.dumps(str(repo))}\nworktree_root = {json.dumps(str(tmp_path))}\nbase = \"main\"\n"
        f"[land]\nenabled = true\ntest = {json.dumps(shlex.quote(str(script)) + ' {dir}')}\n"
        '[[lanes]]\nname = "app"\npath = "app"\n'
    )
    ports = open_landing(Path(__file__).resolve().parents[3] / "bin")
    ports.home = tmp_path / "home"
    team = ports.team(manifest)
    command = ["git", "-C", str(repo), "worktree", "list", "--porcelain"]
    before = subprocess.check_output(command, text=True)

    zit_reds_at(ports, team, "app", head, {"app/tests/test_x.py::test_a"})

    assert observed.is_file()
    seen = [json.loads(line) for line in observed.read_text().splitlines()]
    assert seen
    assert all(Path(row["cwd"]).resolve().is_relative_to(scratch.resolve()) for row in seen)
    assert subprocess.check_output(command, text=True) == before
    assert not list(scratch.glob("dan-zit-*"))
    assert not any(line.startswith("worktree ") and "dan-zit-" in line
                   for row in seen for line in row["worktrees"].splitlines())
