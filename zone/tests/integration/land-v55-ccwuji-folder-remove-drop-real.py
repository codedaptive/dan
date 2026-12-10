"""Removing an unjoined request folder with real ccwuji."""
import importlib
import json
import os
import subprocess
from types import SimpleNamespace

import pytest

cl = importlib.import_module("land-v55-setup").load_entry("cl_ccwuji_folder_remove_drop", run=None)
pytestmark = pytest.mark.skipif(os.environ.get("CODETEAM_TEST_GROUP") != "integration", reason="integration only")


@pytest.mark.parametrize("drop, reason, expected_exit", [
    (False, None, 1),
    (True, "work is no longer needed", 0),
], ids=["refused-without-drop", "removed-with-drop"])
def test_folder_remove_unjoined(ccwuji_sandbox, tmp_path, monkeypatch, capsys, drop, reason, expected_exit):
    _, command, ccwuji, make_repo = ccwuji_sandbox
    repo = make_repo("Test", ("a",), ("integration", "zone/a"))
    command(repo, "git", "config", "user.name", "Test")
    command(repo, "git", "config", "user.email", "test@example.invalid")
    manifest = tmp_path / "team.toml"
    manifest.write_text(f'repo = "{repo}"\nworktree_root = "{tmp_path / "team"}"\nbase = "main"\n'
                        '[[lanes]]\nname = "a"\npath = "a"\ntest = "true"\n'
                        '[land]\nv55 = true\nhistory = "ccwuji"\nseed_index = false\n')
    monkeypatch.setenv("CODETEAM_MANIFEST", str(manifest))
    team = cl.Team(manifest, create=True)
    cl.ensure_ccwuji_repo(team)
    request = tmp_path / "request"
    ccwuji(repo, "folder", "request", "a", "rwt-w", str(request), "--paths", "a", "--actor", "test")
    (request / "a/file").write_text("unjoined work\n")
    ccwuji(request, "save", "unjoined work")
    tip = command(repo, "git", "rev-parse", "refs/heads/req/a/rwt-w")
    assert subprocess.run(["git", "merge-base", "--is-ancestor", tip, "zone/a"], cwd=repo).returncode == 1
    team.save_wo({"wo": "w", "zone": "a", "tree": str(request), "v55": True, "workspace": "rwt-w"})
    live = team.wo_file("w")
    retired = live.with_suffix(".retired.json")

    try:
        cl.cmd_folder_remove(team, SimpleNamespace(wo="w", force=False, drop=drop, reason=reason))
        exit_code = 0
    except SystemExit as exc:
        exit_code = exc.code
    assert exit_code == expected_exit
    if not drop:
        error = capsys.readouterr().err
        assert "w" in error
        assert "is not contained in" in error
        assert request.is_dir()
        assert live.exists()
        assert not retired.exists()
        return

    assert not request.exists()
    assert command(repo, "git", "for-each-ref", "--format=%(refname)", "refs/heads/req/a/rwt-w") == ""
    assert tip in command(repo, "git", "for-each-ref", "--format=%(objectname)", "refs/wuji/dropped/").splitlines()
    assert not live.exists()
    record = json.loads(retired.read_text())
    assert record["removed_by"] == "folder-remove"
    assert record["drop_reason"] == "work is no longer needed"
