"""A failure no squash owns goes to the base run (off_path_failure), from fail_landing and fail_batch."""
import importlib
import os
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

cl = importlib.import_module("land-v55-setup").load_entry("cl_fail_batch", env={"SSH_AUTH_SOCK": "/tmp/test-agent.sock"})
pytestmark = pytest.mark.skipif(os.environ.get("CODETEAM_TEST_GROUP") != "integration", reason="integration only")


@pytest.fixture
def setup(monkeypatch):
    team = SimpleNamespace(dir=Path("/team"), zones={}, notify=Mock(), c=lambda role, default: "orc-session")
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


@pytest.mark.parametrize("placed", [True, False], ids=["unmatched", "nothing-placed"])
def test_unowned_failure_on_single_landing(setup, monkeypatch, placed):
    # The base run decides (off_path_failure, SPEC v5.5 §11 "What a publish runs").
    team, _, _ = setup
    rec = {"base": "BASE", "change_id": "A", "commit": "cA", "zone": "app"}
    unowned = ["lib/b.py:9 bad"] if placed else []
    monkeypatch.setattr(cl, "placed_failures", Mock(return_value=(unowned, [])))
    cl.failing_members.return_value = ({}, unowned)
    cl.fail_landing(team, rec, Path("/integration"), ["lib/b.py:9 bad"], Path("/cfg"))
    cl.off_path_failure.assert_called_once_with(team, rec, Path("/integration"), Path("/cfg"), "land-verdict", unowned)
    cl.publish_landing.assert_not_called()
    cl.drop_approval.assert_not_called()


@pytest.mark.parametrize("placed", [True, False], ids=["unmatched", "nothing-placed"])
def test_unowned_failure_on_batch_under_ccwuji_goes_to_the_base_run(setup, monkeypatch, placed):
    team, rec, _ = setup
    unowned = ["lib/b.py:9 bad"] if placed else []
    monkeypatch.setattr(cl, "placed_failures", Mock(return_value=(unowned, [])))
    cl.failing_members.return_value = ({}, unowned)
    cl.fail_batch(team, rec, Path("/integration"), ["lib/b.py:9 bad"], Path("/cfg"))
    cl.off_path_failure.assert_called_once_with(team, rec, Path("/integration"), Path("/cfg"), "land-verdict", unowned)
    for fake in (cl.reset_batch, cl.land_batch, cl.drop_approval, cl.publish_batch, team.notify):
        fake.assert_not_called()


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-q"]))
