"""Fixtures shared by land-v55-fail_batch-off-path.py and land-v55-placeless-owed.py, the two files G7's off-path
routing and placeless filing tests are split into: the loaded script, setup, real, resets and owed_failures."""
import importlib
import json
import os
from contextlib import nullcontext
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

cl = importlib.import_module("land-v55-setup").load_entry("cl_fail_batch", env={"SSH_AUTH_SOCK": "/tmp/test-agent.sock"})
pytestmark = pytest.mark.skipif(os.environ.get("CODETEAM_TEST_GROUP") != "integration", reason="integration only")


@pytest.fixture
def setup(monkeypatch):
    team = SimpleNamespace(dir=Path("/team"), repo=Path("/team/repo"), zones={}, notify=Mock(), c=lambda role, default: "orc-session")
    team.real = {name: getattr(cl, name) for name in ("failing_members", "off_path_failure", "publish_batch", "save_record")}
    rec = {"base": "BASE", "batch": [{"change_id": "A", "commit": "cA", "zone": "app"}, {"change_id": "B", "commit": "cB", "zone": "lib"},
                                     {"change_id": "C", "commit": "cC", "zone": "web"}]}
    rest = {"base": "BASE", "batch": [{"change_id": "B", "zone": "lib"}, {"change_id": "C", "zone": "web"}]}
    monkeypatch.setattr(cl, "landing_members", lambda rec: rec.get("batch", [rec]), raising=False)
    monkeypatch.setattr(cl, "zone_coordinator", lambda team, zone: team.c("orchestrator", "orc") if zone == "orc" else "coord-" + zone)
    monkeypatch.setattr(cl, "failing_members", Mock(return_value=({"A": ["app/a.py:3 bad"]}, [])), raising=False)
    monkeypatch.setattr(cl, "owning_zone", Mock(return_value="outside"))
    monkeypatch.setattr(cl, "reset_batch", Mock(return_value="BASE"), raising=False)
    monkeypatch.setattr(cl, "land_batch", Mock(return_value=(Path("/integration"), rest)), raising=False)
    monkeypatch.setattr(cl, "wait_for_verdict", Mock(), raising=False)
    monkeypatch.setattr(cl, "publish_batch", Mock(), raising=False)
    monkeypatch.setattr(cl, "publish_landing", Mock())
    monkeypatch.setattr(cl, "save_record", Mock())
    monkeypatch.setattr(cl, "drop_approval", Mock())
    monkeypatch.setattr(cl, "off_path_failure", Mock(), raising=False)
    return team, rec, rest
@pytest.fixture
def real(setup, monkeypatch, tmp_path):
    """land's own code for real, with save_record writing into tmp_path; publish's neighbours faked."""
    team, batch, _ = setup
    monkeypatch.undo()
    team.dir, team.m, team.integration = tmp_path, {}, "integration"
    for position, member in enumerate(batch["batch"]):
        member.update(position=position, changed=[])
    batch["time"] = "now"
    team.real.update(reset_landing=cl.reset_landing, reset_batch=cl.reset_batch)
    monkeypatch.setattr(cl, "recorded_positions", Mock(return_value={"refs/heads/main": "BASE"}))
    monkeypatch.setattr(cl, "approvals_lock", lambda team: nullcontext())
    monkeypatch.setattr(cl, "zone_coordinator", lambda team, zone: "coord-" + zone)
    for name in ("integration_proven", "record_publish_evidence", "record_positions", "drop_taken_receipts",
                 "move_live_checkout", "mark_approval_published", "close_published_fixes", "file_held_findings",
                 "ask_review", "move_published_zones", "g7_fix_forward"):
        monkeypatch.setattr(cl, name, Mock())
    monkeypatch.setattr(cl, "reset_landing", Mock(return_value="BASE"))
    monkeypatch.setattr(cl, "reset_batch", Mock(return_value="BASE"))
    monkeypatch.setattr(cl, "squash_wos", Mock(return_value=None))
    monkeypatch.setattr(cl.codeteam_jj, "publish", Mock(return_value="TIP"))
    return team, batch


def owed_failures(team):
    path = team.dir / cl.OWED_FILE
    return [entry["failures"] for entry in json.loads(path.read_text())] if path.exists() else []

@pytest.fixture
def resets(real, monkeypatch):
    """real, with reset_landing and reset_batch real too (reset_onto faked) and rec saved waiting in LANDING_FILE."""
    team, batch = real
    for name in ("reset_landing", "reset_batch"):
        monkeypatch.setattr(cl, name, team.real[name])
    monkeypatch.setattr(cl, "reset_onto", Mock(return_value="BASE"))
    monkeypatch.setattr(cl, "drop_approval", Mock())
    single = {**batch["batch"][0], "base": "BASE", "time": "now"}

    def waiting(rec, placeless):
        rec["g7_placeless"] = placeless
        cl.save_record(team.dir / cl.LANDING_FILE, rec)
        return rec
    return team, batch, single, waiting

