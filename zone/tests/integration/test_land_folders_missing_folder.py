# codechi:test zit
import json
import re
import shutil
from types import SimpleNamespace

import pytest
from dan.landing.folders.remove import cmd_folder_remove

from real_requests import real_request


@pytest.fixture(params=["registered", "pruned", "joined-registered"])
def missing_request(request, tmp_path, monkeypatch):
    repo, ports, team, wuji, tree, base, git = real_request(tmp_path, monkeypatch)
    (tree / "app/own.txt").write_text("unjoined change\n")
    wuji.save(tree, ("app/own.txt",), "unjoined change")
    tip = git(tree, "rev-parse", "HEAD")
    rec = {"wo": "rwt-R", "zone": "app", "workspace": "rwt-R", "bookmark": "zone/app",
           "tree": str(tree), "zone_boundary": base, "paths": ["app"]}
    if request.param == "joined-registered":
        rec["joined"] = "2026-01-01T00:00:00Z"
        rec["joined_tip"] = base
    team.save_wo(rec)
    if request.param == "pruned":
        git(repo, "worktree", "remove", "--force", "--force", str(tree))
    else:
        shutil.rmtree(tree)
    registered = str(tree) in git(repo, "worktree", "list", "--porcelain")
    assert registered == (request.param != "pruned")
    return repo, ports, team, tip, git


def _assert_retired_and_reachable(case, output):
    repo, _, team, tip, git = case
    live = team.wo_file("rwt-R")
    retired = live.with_suffix(".retired.json")
    assert not live.exists()
    assert json.loads(retired.read_text())["removed_by"] == "folder-remove"
    refs = git(repo, "for-each-ref", "--format=%(refname) %(objectname)",
               "refs/heads/req/app/rwt-R", "refs/wuji/dropped/",
               "refs/backup/folder-remove/app/rwt-R").splitlines()
    assert any(oid == tip and ref in output for ref, oid in (line.split() for line in refs))


@pytest.mark.parametrize("force,drop", [(True, False), (False, True)], ids=["force", "drop"])
def test_missing_folder_retires_with_tip_named(missing_request, capsys, force, drop):
    repo, ports, team, tip, git = missing_request
    before = team.wo("rwt-R")
    registered = before["tree"] in git(repo, "worktree", "list", "--porcelain")
    result = 0
    try:
        cmd_folder_remove(ports, team, SimpleNamespace(wo="rwt-R", force=force, drop=drop,
                                                       reason="abandoned" if drop else None))
    except SystemExit as error:
        result = error.code
    captured = capsys.readouterr()
    output = captured.out + captured.err
    if force and not drop and registered and "joined" not in before:
        assert result == 1, output
        assert "--drop --reason" in output
        assert team.wo("rwt-R") == before
        assert not team.wo_file("rwt-R").with_suffix(".retired.json").exists()
        assert not git(repo, "for-each-ref", "refs/backup/folder-remove/", "refs/wuji/dropped/")
        assert git(repo, "rev-parse", "refs/heads/req/app/rwt-R") == tip
        return
    assert result == 0, output
    _assert_retired_and_reachable(missing_request, output)
    retired = json.loads(team.wo_file("rwt-R").with_suffix(".retired.json").read_text())
    if not registered:
        assert "drop_reason" not in retired
        assert git(repo, "rev-parse", "refs/heads/req/app/rwt-R") == tip
    elif force and not drop:
        assert "refs/backup/folder-remove/app/rwt-R" in output
        assert "refs/backup/folder-remove/app/rwt-R" in retired.get("drop_reason", "")


def test_missing_folder_refusal_names_a_working_flag(missing_request, capsys):
    _, ports, team, _, _ = missing_request
    with pytest.raises(SystemExit) as stopped:
        cmd_folder_remove(ports, team, SimpleNamespace(wo="rwt-R", force=False, drop=False, reason=None))
    captured = capsys.readouterr()
    output = captured.out + captured.err
    assert stopped.value.code != 0
    assert team.wo_file("rwt-R").exists()
    flags = set(re.findall(r"--(?:force|drop)\b", output))
    assert flags, output
    if "--drop" in flags:
        assert "--reason" in output
    result = 0
    try:
        cmd_folder_remove(ports, team, SimpleNamespace(wo="rwt-R", force="--force" in flags,
                                                       drop="--drop" in flags,
                                                       reason="abandoned" if "--drop" in flags else None))
    except SystemExit as error:
        result = error.code
    captured = capsys.readouterr()
    output = captured.out + captured.err
    assert result == 0, output
    _assert_retired_and_reachable(missing_request, output)
