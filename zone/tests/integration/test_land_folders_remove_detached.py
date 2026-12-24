# codechi:test zit
import json
import os
from types import SimpleNamespace

import pytest

from dan.landing.folders.remove import cmd_folder_remove
from dan.landing.land_files import LANDING_FILE
from real_requests import real_request


def _locked(git, repo, folder):
    listing = git(repo, "worktree", "list", "--porcelain").split("\n\n")
    record = next(r for r in listing if r.startswith(f"worktree {os.path.realpath(folder)}\n"))
    return any(line.startswith("locked") for line in record.splitlines())


@pytest.mark.parametrize("scenario", ["detached-on-base", "detached-on-running-line", "detached-on-neither",
                                      "git-made-on-base"])
def test_folder_remove_detached(tmp_path, monkeypatch, capsys, scenario):
    repo, ports, team, wuji, request, base, git = real_request(tmp_path, monkeypatch)
    (request / "app/own.txt").write_text("detached work\n")
    wuji.save(request, ("app/own.txt",), "detached work")
    tip = git(request, "rev-parse", "HEAD")
    if scenario in ("detached-on-base", "git-made-on-base"):
        git(repo, "update-ref", f"refs/heads/{team.m['base']}", tip)
    elif scenario == "detached-on-running-line":
        git(repo, "update-ref", f"refs/heads/{team.integration}", tip)
    if scenario not in ("detached-on-base", "git-made-on-base"):
        (team.dir / LANDING_FILE).write_text(json.dumps({"base": base}))
    folder = request
    if scenario == "git-made-on-base":
        folder = tmp_path / "wo/app/rwt-G"
        git(repo, "worktree", "add", "--detach", str(folder), tip)
    else:
        git(request, "checkout", "--detach", tip)
    assert _locked(git, repo, folder) == (scenario != "git-made-on-base")
    rec = {"wo": folder.name, "zone": "app", "workspace": "rwt-R", "bookmark": "zone/app",
           "tree": str(folder), "zone_boundary": base, "paths": ["app"]}
    team.save_wo(rec)
    live = team.wo_file(folder.name)
    retired = live.with_suffix(".retired.json")
    try:
        cmd_folder_remove(ports, team, SimpleNamespace(wo=folder.name, force=False, drop=False, reason=None))
        result = 0
    except SystemExit as error:
        result = error.code
    if scenario == "detached-on-neither":
        assert result == 1
        assert folder.is_dir() and team.wo(folder.name) == rec and not retired.exists()
        output = capsys.readouterr()
        assert "no branch" in output.out + output.err
        assert tip in output.out + output.err
    else:
        assert result == 0
        assert not folder.exists() and not live.exists()
        assert json.loads(retired.read_text())["removed_by"] == "folder-remove"
