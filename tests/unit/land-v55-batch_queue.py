"""The batch queue is ordered by approval, then change ID."""
import importlib.machinery
import importlib.util
import json
import subprocess
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

import pytest

loader = importlib.machinery.SourceFileLoader("cl_batch_queue", str(Path(__file__).resolve().parents[2] / "bin/codeteam-land"))
spec = importlib.util.spec_from_loader(loader.name, loader)
cl = importlib.util.module_from_spec(spec)
with patch.dict("os.environ", {"SSH_AUTH_SOCK": "/tmp/test-agent.sock"}), patch.object(subprocess, "run", return_value=SimpleNamespace(stdout="", returncode=0)):
    loader.exec_module(cl)


def test_approved_squashes_sorted_by_approval_and_id_excluding_missing_folders_and_approvals(tmp_path, monkeypatch):
    team = SimpleNamespace(root=tmp_path, dir=tmp_path / "team")
    (team.dir / "approvals").mkdir(parents=True)
    for zone in ["z1", "z2", "z3", "z4", "z5"]:
        (team.root / "zwt" / zone).mkdir(parents=True)
    for change, timestamp in [("Z", "2026-01-02T00:00:00Z"), ("B", "2026-01-01T00:00:00Z"), ("A", "2026-01-01T00:00:00Z")]:
        (team.dir / "approvals" / (change + ".json")).write_text(json.dumps({"approved": timestamp}))
    monkeypatch.setattr(cl, "v55_zones", lambda team: ["z1", "z2", "z3", "z4", "z5", "absent"])
    squash = Mock(side_effect=lambda team, zone, cfg: {"z1": "Z", "z2": "B", "z3": "A", "z4": "N", "z5": None}[zone])
    monkeypatch.setattr(cl, "zone_squash", squash)
    monkeypatch.setattr(cl, "approved_commit", lambda team, change: "COMMIT" if change in ("Z", "A", "B") else None)
    assert cl.batch_queue(team, Path("/cfg")) == ["A", "B", "Z"]
    assert all(call.args[1] != "absent" for call in squash.call_args_list)


@pytest.fixture
def two_approved_squashes(tmp_path, monkeypatch):
    team = SimpleNamespace(root=tmp_path, dir=tmp_path / "team")
    (team.dir / "approvals").mkdir(parents=True)
    for zone in ["z1", "z2"]:
        (team.root / "zwt" / zone).mkdir(parents=True)
    monkeypatch.setattr(cl, "v55_zones", lambda team: ["z1", "z2"])
    monkeypatch.setattr(cl, "zone_squash", lambda team, zone, cfg: {"z1": "A", "z2": "Y"}[zone])
    monkeypatch.setattr(cl, "approved_commit", lambda team, change: "COMMIT")
    return team


def test_approval_time_precedes_change_id(two_approved_squashes):
    team = two_approved_squashes
    (team.dir / "approvals" / "A.json").write_text(json.dumps({"approved": "2026-01-03T00:00:00Z"}))
    (team.dir / "approvals" / "Y.json").write_text(json.dumps({"approved": "2026-01-01T00:00:00Z"}))
    assert cl.batch_queue(team, Path("/cfg")) == ["Y", "A"]


def test_approval_time_orders_instants_across_utc_offsets(two_approved_squashes):
    team = two_approved_squashes
    (team.dir / "approvals" / "A.json").write_text(json.dumps({"approved": "2026-01-01T06:00:00+00:00"}))
    (team.dir / "approvals" / "Y.json").write_text(json.dumps({"approved": "2026-01-01T10:00:00+05:00"}))
    assert cl.batch_queue(team, Path("/cfg")) == ["Y", "A"]


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-q"]))
