# codechi:test zit
import json
import os
import shutil
from pathlib import Path
from types import SimpleNamespace

import pytest
from dan.landing.checks.g7 import cmd_g7_run
from dan.landing.land_files import INTEGRATION_FOLDER, LANDING_FILE, POSITIONS_FILE, SETS_FILE
from dan.landing.publication.batch import publish_batch
from dan.landing.shared.records import save_record
from dan.paths.landing import PUBLISHED_FILE
from dan.paths.wuji import ccwuji_binary
from dan.testing.wujiflow import approved_landing
from test_landing_sets_held import make_held_set_case


@pytest.mark.parametrize("jin,fast_forward", [
    pytest.param(0, False, id="jin0"),
    pytest.param(2, False, id="jin2"),
    pytest.param(0, True, id="first-fast-forward"),
])
def test_batch_publishes_g7_evidence(tmp_path, monkeypatch, jin, fast_forward):
    if shutil.which(ccwuji_binary(os.path.expanduser)) is None:
        pytest.skip("ccwuji is unavailable at the path used by the Wuji port")
    ports, team, git, repo, app, web, _, _ = make_held_set_case(
        tmp_path, monkeypatch, "outside_set", Path(__file__).resolve().parents[3] / "bin")
    team.m["land"]["jin"] = jin
    team.zone_moves_after_lock = []
    save_record(ports, team.dir / SETS_FILE, {})
    base = git(repo, "rev-parse", "main")
    git(repo, "branch", "integration", base)
    members = []
    wuji = ports.history.wuji
    for zone, folder in (("app", app), ("web", web)):
        wuji.join(folder)
        squash = wuji.squash(repo, zone, f"{zone} review")
        if fast_forward and zone == "app":
            wuji.add_evidence(repo, "approval", squash["commit"])
            git(repo, "merge-base", "--is-ancestor", base, squash["commit"])
            git(repo, "update-ref", "refs/heads/integration", squash["commit"], base)
            position = squash["commit"]
            wuji.add_evidence(repo, "g7-passed", position)
        else:
            position = approved_landing(wuji, repo, squash["commit"])
        members.append({"zone": zone, "commit": squash["commit"], "change_id": squash["change_id"],
                        "position": position, "changed": []})
    integration = team.root / INTEGRATION_FOLDER
    git(repo, "worktree", "add", str(integration), "integration")
    save_record(ports, team.dir / POSITIONS_FILE, {"refs": {"refs/heads/main": base}})
    save_record(ports, team.dir / LANDING_FILE, {
        "batch": members, "base": base, "time": "2026-01-01T00:00:00+00:00",
        "g7": [{"step": "app", "command": "true"}],
    })
    if jin == 2:
        ports.jin = SimpleNamespace(prove=lambda *args, **kwargs: {
            "exit": 0, "tests": [{"test": "proof", "result_id": "proof", "outcome": "pass",
                                  "answered": True, "disputed": False}],
            "refusal": None, "findings": [],
        })
    with pytest.raises(SystemExit) as result:
        cmd_g7_run(ports, team, SimpleNamespace(step=None))
    assert result.value.code == 0
    rec = json.loads((team.dir / LANDING_FILE).read_text())
    publish_batch(ports, team, rec, integration, g7_passed=True)
    rows = [json.loads(line) for line in (team.dir / PUBLISHED_FILE).read_text().splitlines()]
    assert [row["zone"] for row in rows] == ["app", "web"]
    jobs = [json.loads(line) for line in (team.root / "land" / "docs-queue.jsonl").read_text().splitlines()]
    assert [job["squash"] for job in jobs] == [member["change_id"] for member in members]
    assert members[0]["position"] != members[1]["position"]
    assert members[-1]["position"] == git(repo, "rev-parse", "main")
    if fast_forward:
        assert members[0]["position"] == members[0]["commit"]
    assert [job["commit"] for job in jobs] == [member["position"] for member in members]
    for row in rows:
        if jin == 0:
            assert row.get("g7_result") == {
                "steps": [{"step": "app", "outcome": "PASS"}], "passed": 1, "failed": 0,
            }
        else:
            assert "g7_result" not in row
            assert row.get("result_ids") == ["proof"]
