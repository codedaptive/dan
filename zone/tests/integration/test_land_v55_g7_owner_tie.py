"""G7 attributes ambiguous ownership through the failure's frame files."""
import importlib.machinery
import importlib.util
import os
from pathlib import Path
import sys
from types import SimpleNamespace
from unittest.mock import Mock

import pytest


pytestmark = pytest.mark.skipif(
    os.environ.get("CODETEAM_TEST_GROUP", "unit") != "integration",
    reason="integration group only; run with CODETEAM_TEST_GROUP=integration",
)

ROOT = Path(__file__).resolve().parents[3]


@pytest.fixture
def attribution(tmp_path, monkeypatch):
    for key in list(os.environ):
        if key.startswith(("GIT_", "JJ_", "CODETEAM_", "HERDR_")):
            monkeypatch.delenv(key)
    monkeypatch.setenv("SSH_AUTH_SOCK", str(tmp_path / "ssh.sock"))
    monkeypatch.setenv("CODETEAM_QUEUE_DIR", str(tmp_path / "queue"))
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", os.devnull)
    monkeypatch.setenv("GIT_CONFIG_NOSYSTEM", "1")
    monkeypatch.setenv("GIT_TERMINAL_PROMPT", "0")
    loader = importlib.machinery.SourceFileLoader("owner_tie_codeteam_land", str(ROOT / "bin/codeteam-land"))
    cl = importlib.util.module_from_spec(importlib.util.spec_from_loader(loader.name, loader))
    monkeypatch.setitem(sys.modules, loader.name, cl)
    loader.exec_module(cl)
    monkeypatch.setattr(cl, "index_root", lambda team, folder: tmp_path)
    monkeypatch.setattr(cl, "landing_members", lambda rec: rec["batch"])
    monkeypatch.setattr(cl, "zone_coordinator", lambda team, zone: zone)
    team = SimpleNamespace(repo=tmp_path, zones={}, notify=Mock(), c=lambda key, default: default)
    rec = {"batch": [
        {"change_id": "A", "zone": "data", "commit": "CA", "changed": ["lab/a.py"]},
        {"change_id": "B", "zone": "training", "commit": "CB", "changed": ["lab/b.py"]},
    ]}
    return cl, team, tmp_path, rec


@pytest.mark.parametrize("zones", [
    pytest.param({"data": ["."], "training": ["."]}, id="dot-zones"),
    pytest.param({"data": ["lab"], "training": ["lab"]}, id="specific-tie"),
])
def test_failing_members_attributes_tied_owners_by_frame(attribution, zones):
    cl, team, folder, rec = attribution
    team.zones = zones
    assert cl.failing_members(team, folder, rec, ["lab/b.py:3 failed"]) == (
        {"B": ["lab/b.py:3 failed"]}, [])
    team.notify.assert_not_called()
