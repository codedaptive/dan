# codechi:test zit
import json
import subprocess
from types import SimpleNamespace

import pytest

from dan.landing.folders.remove import cmd_folder_remove
from real_requests import real_request


@pytest.mark.parametrize("scenario,expected", [
    ("published-squash", 0),
    ("published-ancestor", 0),
    ("joined-unpublished", 1),
    ("unlanded", 1),
])
def test_folder_remove_force_published(tmp_path, monkeypatch, capsys, scenario, expected):
    repo, ports, team, wuji, request, base, git = real_request(tmp_path, monkeypatch)
    (request / "app/own.txt").write_text("request work\n")
    wuji.save(request, ("app/own.txt",), "request work")
    rec = {"wo": "rwt-R", "zone": "app", "workspace": "rwt-R", "bookmark": "zone/app",
           "tree": str(request), "zone_boundary": base, "paths": ["app"]}
    if scenario != "unlanded":
        wuji.join(request)
        joined_tip = git(repo, "rev-parse", "refs/heads/zone/app")
        rec.update(joined="2026-01-01T00:00:00Z", joined_tip=joined_tip)
        (repo / "app/zone.txt").write_text("new base\n")
        git(repo, "add", "app/zone.txt")
        git(repo, "commit", "-m", "advance base")
        git(request, "rebase", "main")
        tip = git(request, "rev-parse", "HEAD")
        assert subprocess.run(["git", "merge-base", "--is-ancestor", tip, "zone/app"],
                              cwd=repo, capture_output=True).returncode == 1
        if scenario == "published-squash":
            source = git(repo, "commit-tree", f"{joined_tip}^{{tree}}", "-p", joined_tip, "-m", "zone advance")
            git(repo, "update-ref", "refs/heads/zone/app", source)
            git(repo, "merge", "--squash", "zone/app")
            git(repo, "commit", "-m", "squash app", "-m",
                f"Wuji-Change-Id: app-change\nWuji-Zone: app\nWuji-Squash-Of: {source}")
            assert subprocess.run(["git", "merge-base", "--is-ancestor", joined_tip, "main"],
                                  cwd=repo, capture_output=True).returncode == 1
        elif scenario == "published-ancestor":
            git(repo, "merge", "--no-ff", "zone/app", "-m", "publish app")
    tip = git(request, "rev-parse", "HEAD")
    team.save_wo(rec)
    live = team.wo_file("rwt-R")
    before = live.read_bytes()
    retired = live.with_suffix(".retired.json")
    try:
        cmd_folder_remove(ports, team, SimpleNamespace(wo="rwt-R", force=True, drop=False, reason=None))
        result = 0
    except SystemExit as error:
        result = error.code
    output = capsys.readouterr()
    assert result == expected, output.out + output.err
    if expected == 0:
        assert not request.exists()
        assert not live.exists()
        assert json.loads(retired.read_text())["removed_by"] == "folder-remove"
    else:
        assert request.is_dir()
        assert live.read_bytes() == before
        assert not retired.exists()
        assert git(repo, "rev-parse", "refs/heads/req/app/rwt-R") == tip
        assert ("--drop --reason" if scenario == "unlanded" else joined_tip) in output.out + output.err
