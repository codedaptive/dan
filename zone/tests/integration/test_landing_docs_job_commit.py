# codechi:test zit
import json
import os
import shutil
from pathlib import Path

import pytest
from dan.landing.land_files import INTEGRATION_FOLDER, LANDING_FILE, POSITIONS_FILE, SETS_FILE
from dan.landing.publication.single import publish_landing
from dan.landing.shared.records import save_record
from dan.model.errors import JjError
from dan.paths.landing import PUBLISHED_FILE
from dan.paths.wuji import ccwuji_binary
from dan.testing.wujiflow import approved_landing
from test_landing_sets_held import make_held_set_case


@pytest.mark.parametrize("checkout", ["detached", "checked-out"])
def test_single_publish_docs_job(tmp_path, monkeypatch, checkout):
    if shutil.which(ccwuji_binary(os.path.expanduser)) is None:
        pytest.skip("ccwuji is unavailable at the path used by the Wuji port")
    ports, team, git, repo, app, _, _, _ = make_held_set_case(
        tmp_path, monkeypatch, "outside_set", Path(__file__).resolve().parents[3] / "bin")
    team.m["land"]["jin"] = 0
    team.zone_moves_after_lock = []
    save_record(ports, team.dir / SETS_FILE, {})
    base = git(repo, "rev-parse", "main")
    git(repo, "branch", "integration", base)
    wuji = ports.history.wuji
    wuji.join(app)
    squash = wuji.squash(repo, "app", "app review")
    landed = approved_landing(wuji, repo, squash["commit"])
    integration = team.root / INTEGRATION_FOLDER
    git(repo, "worktree", "add", str(integration), "integration")
    rec = {"zone": "app", "commit": squash["commit"], "change_id": squash["change_id"],
           "position": landed, "changed": [], "base": base, "time": "2026-01-01T00:00:00+00:00"}
    save_record(ports, team.dir / POSITIONS_FILE, {"refs": {"refs/heads/main": base}})
    save_record(ports, team.dir / LANDING_FILE, rec)
    if checkout == "checked-out":
        with pytest.raises(JjError, match="checked-out"):
            publish_landing(ports, team, squash["change_id"], rec, integration, g7_passed=True)
        assert git(repo, "rev-parse", "main") == base
        assert not (team.dir / PUBLISHED_FILE).exists()
        assert not (team.root / "land" / "docs-queue.jsonl").exists()
        return
    git(repo, "checkout", "--detach")
    publish_landing(ports, team, squash["change_id"], rec, integration, g7_passed=True)
    [row] = [json.loads(line) for line in (team.dir / PUBLISHED_FILE).read_text().splitlines()]
    [job] = [json.loads(line) for line in (team.root / "land" / "docs-queue.jsonl").read_text().splitlines()]
    assert row["landed"] == landed == git(repo, "rev-parse", "main")
    assert job["squash"] == squash["change_id"]
    assert job["commit"] == landed
