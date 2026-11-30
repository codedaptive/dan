"""Widen through zone-tool's entry adds a newly committed owned file, and widen_request_folder adds a working-copy file
under an owned glob that git does not ignore."""
import importlib
import importlib.util
import os
from pathlib import Path
import subprocess

import pytest

support = importlib.import_module("land-v55-folder-widen-sandbox")
sandbox = support.sandbox
JJ = support.JJ
cl = support.cl
pytestmark = [
    pytest.mark.skipif(os.environ.get("CODETEAM_TEST_GROUP", "unit") != "integration", reason="zone integration only"),
    pytest.mark.skipif(not Path(JJ).is_file(), reason="jj is not installed"),
]


def test_widen_entry_adds_new_committed_owned_file(sandbox, capsys):
    patterns = [f"share/unused_{i}_*.py" for i in range(4)]
    team = sandbox.configure([], owns=["app", "share/codeteam_*.py", *patterns])
    sandbox.cut(team, "entry")
    folder = Path(team.wo("entry")["tree"])
    env = dict(os.environ, GIT_INDEX_FILE=str(sandbox.repo.parent / "entry-index"))

    def git(*args, input=None):
        return subprocess.run(["git", *args], cwd=sandbox.repo, env=env, input=input,
                              check=True, capture_output=True, text=True).stdout.strip()

    git("read-tree", "zone/app")
    blob = git("hash-object", "-w", "--stdin", input="new\n")
    entries = "".join(f"100644 {blob}\tbulk/group{i // 20}/part{i // 10}/file{i}.txt\n"
                      for i in range(40))
    entries += f"100644 {blob}\tshare/codeteam_new.py\n"
    git("update-index", "--index-info", input=entries)
    tree = git("write-tree")
    commit = git("commit-tree", tree, "-p", "zone/app", "-m", "bulk tree and new owned file")
    git("update-ref", "refs/heads/zone/app", commit)
    sandbox.jj(team, sandbox.repo, "git", "import")
    subprocess.run([JJ, "new", commit], cwd=folder, env=dict(os.environ, JJ_CONFIG=str(cl.jj_config(team))),
                   check=True, capture_output=True, text=True)

    module_path = Path(__file__).resolve().parents[3] / "share/codeteam_jj_widen_request.py"
    spec = importlib.util.spec_from_file_location("folder_widen_request", module_path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    module.jj_widen_request(folder, dict(os.environ, CODETEAM_MANIFEST=str(sandbox.repo.parent / "team.toml"),
                                         JJ_CONFIG=str(cl.jj_config(team))))
    stderr = capsys.readouterr().err
    assert "zone-tool: request folder not widened" not in stderr, stderr
    assert "share/codeteam_new.py" in sandbox.jj(team, folder, "sparse", "list").splitlines()
    assert "share/codeteam_new.py" in team.wo("entry")["paths"]


def test_widen_regression_untracked_owned_glob_file(sandbox):
    team = sandbox.configure([], owns=["app", "share/codeteam_*.py"])
    sandbox.cut(team, "untracked")
    folder = Path(team.wo("untracked")["tree"])
    (folder / "share").mkdir(exist_ok=True)
    (folder / "share/codeteam_new.py").write_text("new = True\n")
    (folder / "share/other.py").write_text("other = True\n")
    # Under the owned glob, but ignored by git: never widened.
    (folder / "share/.gitignore").write_text("codeteam_ignored.py\n")
    (folder / "share/codeteam_ignored.py").write_text("ignored = True\n")
    cl.widen_request_folder(team, team.wo("untracked"), cl.jj_config(team))
    sparse = sandbox.jj(team, folder, "sparse", "list").splitlines()
    recorded = team.wo("untracked")["paths"]
    assert "share/codeteam_new.py" in sparse
    assert "share/codeteam_new.py" in recorded
    assert "share/other.py" not in sparse
    assert "share/other.py" not in recorded
    assert "share/codeteam_ignored.py" not in sparse
    assert "share/codeteam_ignored.py" not in recorded
