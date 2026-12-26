# codechi:test zit
import json
import shutil
from pathlib import Path
from types import SimpleNamespace

import pytest

from dan.landing.folders.remove import cmd_folder_remove
from dan.landing.land_files import SETS_FILE
from dan.model.process import Result
from dan.paths.fault_log import fault_log_path
from real_requests import real_request


@pytest.mark.parametrize("force", [False, True], ids=["plain", "force"])
@pytest.mark.parametrize(
    "scenario",
    ["dead-findings", "locked", "no-git-cache", "no-tip", "unique", "dropped", "reader", "set"],
)
def test_folder_remove_gitless(tmp_path, monkeypatch, capsys, scenario, force):
    repo, ports, team, wuji, request, base, git = real_request(tmp_path, monkeypatch)
    ports.home = tmp_path / "home"
    rec = {"wo": "rwt-R", "zone": "app", "workspace": "rwt-R", "bookmark": "zone/app",
           "tree": str(request), "zone_boundary": base, "paths": ["app"]}
    team.save_wo(rec)
    live = team.wo_file("rwt-R")
    retired = live.with_suffix(".retired.json")
    tip = git(request, "rev-parse", "HEAD")
    branch = "refs/heads/req/app/rwt-R"
    gitdir = tmp_path / "missing-gitdir"
    (request / ".git").unlink()
    if scenario in ("no-git-cache", "no-tip"):
        shutil.rmtree(request / "app")
        (request / ".jin").mkdir()
        (request / ".jin/cache").write_text("cache")
        if scenario == "no-git-cache":
            (request / ".ccting").mkdir()
            (request / ".ccting/index").write_text("cache")
        unreadable = f"no git dir: {request} has no .git"
    else:
        if scenario == "locked":
            gitdir.mkdir()
            (gitdir / "locked").write_text("locked")
            (request / ".git").write_text("gitdir: ../../../missing-gitdir\n")
        else:
            (request / ".git").write_text(f"gitdir: {gitdir}\n")
        unreadable = f"git dir {gitdir} missing"
    if scenario == "unique":
        (request / "run").mkdir()
        (request / "run/queue").write_text("unique work")
    if scenario in ("no-tip", "dropped"):
        git(repo, "update-ref", "-d", branch)
        if scenario == "dropped":
            git(repo, "update-ref", "refs/wuji/dropped/app/rwt-R/x/branch", tip)
    review = {"wo": "rwt-R", "verdict": "FAIL", "finding": "review-one"}
    security = {"wo": "rwt-R", "finding": "security-one"}
    land_files = {}
    for directory, row in (("reviews", review), ("security-held", security)):
        path = team.dir / directory / "app.jsonl"
        path.parent.mkdir(parents=True, exist_ok=True)
        text = "".join(json.dumps(item) + "\n" for item in (row, {**row, "wo": "other"}))
        path.write_text(text)
        land_files[path] = text
    if scenario == "set":
        path = team.dir / SETS_FILE
        path.write_text(json.dumps({"batch-one": {"members": [{"zone": "app", "wo": "rwt-R"}]}}))
        land_files[path] = path.read_text()
    original_run = ports.proc.run

    def run(argv, **kwargs):
        if Path(argv[0]).name == "lsof":
            output = f"p4242\nfcwd\nn{request}/app\n" if scenario == "reader" else ""
            return Result(0, output.encode())
        return original_run(argv, **kwargs)

    monkeypatch.setattr(ports.proc, "run", run)
    before = {str(p.relative_to(request)): p.read_bytes() for p in request.rglob("*") if p.is_file()}
    live_before = live.read_bytes()
    try:
        cmd_folder_remove(ports, team, SimpleNamespace(wo="rwt-R", force=force, drop=False, reason=None))
        result = 0
    except SystemExit as error:
        result = error.code
    output = capsys.readouterr()
    assert {path: path.read_text() for path in land_files} == land_files
    if scenario in ("reader", "set"):
        assert result == 5
        assert ("pid 4242" if scenario == "reader" else "set batch-one") in output.err
        assert live.read_bytes() == live_before and not retired.exists()
        assert {str(p.relative_to(request)): p.read_bytes() for p in request.rglob("*") if p.is_file()} == before
        return
    assert result == 0
    assert not live.exists() and retired.exists()
    record = json.loads(retired.read_text())
    assert record["findings"] == {"unreadable": unreadable, "review_fails": [review], "security_held": [security]}
    if scenario in ("unique", "no-tip"):
        assert request.is_dir()
        assert {str(p.relative_to(request)): p.read_bytes() for p in request.rglob("*") if p.is_file()} == before
        assert "removed_by" not in record
        text = "run/queue" if scenario == "unique" else "tip"
        assert text in record["retired_reason"].lower()
        assert text in (output.out + output.err).lower()
        lines = fault_log_path(ports.home).read_text().splitlines()
        assert len(lines) == 1
        assert all(word in lines[0] for word in ("rwt-R", "Coord-app", text))
    else:
        assert not request.exists()
        assert record["removed_by"] == "folder-remove"
