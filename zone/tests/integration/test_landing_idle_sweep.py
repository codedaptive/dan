# codechi:test zit
import json
import re
import time

import pytest

from dan.fakes.clock import FakeClock
from real_requests import real_request


@pytest.mark.parametrize("scenario", ["idle", "configured", "agent", "open", "joined", "kept-closed"])
def test_sweep_idle_folders(tmp_path, monkeypatch, scenario):
    from dan.landing.review.idle_sweep import sweep_idle_folders

    repo, ports, team, wuji, request, base, git = real_request(tmp_path, monkeypatch)
    moved = request.parent / "R"
    git(repo, "worktree", "unlock", str(request))
    git(repo, "worktree", "move", str(request), str(moved))
    git(repo, "worktree", "lock", "--reason", "ccwuji folder", str(moved))
    request = moved
    (request / ".git").write_text("gitdir: ../../../repo/.git/worktrees/rwt-R\n")
    (request / "app/own.txt").write_text("change\n")
    wuji.save(request, ("app/own.txt",), "request change")
    tip = git(request, "rev-parse", "HEAD")
    record = {"wo": "R", "zone": "app", "workspace": "rwt-R", "bookmark": "zone/app",
              "tree": str(request), "zone_boundary": base, "paths": ["app"]}
    if scenario == "agent":
        team.save_wo(record)
        request = request.parent / "agent-abc123"
        wuji.request_folder(repo, "app", "rwt-agent-abc123", request, ("app",))
    elif scenario == "open":
        team.save_wo(record)
    elif scenario == "joined":
        wuji.join(request)
        record["joined"] = "2026-01-01T00:00:00Z"
        team.save_wo(record)
    elif scenario == "kept-closed":
        record["closed"] = {"joined": tip, "branch": "zone/1.x/app"}
        team.save_wo(record)
        team.wo_file("R").rename(team.wo_file("R").with_suffix(".retired.json"))
        assert not team.wo_file("R").exists()
    if scenario == "configured":
        team.cfg.update(idle_hours=2, folder_report=str(team.dir / "custom-report.json"))
    ports.clock = FakeClock(time.time() + (3 if scenario == "configured" else 7) * 3600)
    report_path = team.dir / ("custom-report.json" if scenario == "configured" else "folder-sweep.json")

    sweep_idle_folders(team, ports=ports)

    removed = scenario in ("idle", "configured")
    assert request.exists() is not removed
    report = json.loads(report_path.read_text())
    assert report == {"time": ports.clock.now(), "removed": [{"folder": str(request), "bytes": 57}] if removed else [],
                      "bytes": 57 if removed else 0}
    if scenario in ("idle", "configured"):
        refs = git(repo, "for-each-ref", "--format=%(refname) %(objectname)", "refs/wuji/dropped/app/rwt-R/")
        assert any(re.fullmatch(r"refs/wuji/dropped/app/rwt-R/[^/]+/branch " + tip, line)
                   for line in refs.splitlines())
    if scenario == "open":
        assert team.wo("R") == record
    if scenario == "joined":
        assert team.wo("R") == record
        assert not team.wo_file("R").with_suffix(".retired.json").exists()
    if scenario == "kept-closed":
        assert not team.wo_file("R").exists()
        assert json.loads(team.wo_file("R").with_suffix(".retired.json").read_text()) == record
