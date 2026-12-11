import importlib
import json
import sys
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

setup = importlib.import_module("land-v55-setup")
cl = setup.load_entry("cl_v55_removal_log")


@pytest.mark.parametrize("removal, expected", [
    pytest.param("cancel-reason", {
        "time": "2026-11-21T12:41:00-06:00", "wos": ["w"], "result": "cancelled",
        "reason": "superseded by w2", "by": "Coord-land",
    }, id="cancel-with-reason"),
    pytest.param("cancel-none", {
        "time": "2026-11-21T12:41:00-06:00", "wos": ["w"], "result": "cancelled",
        "reason": "no reason given", "by": "Coord-land",
    }, id="cancel-without-reason"),
    pytest.param("conflict", {
        "time": "2026-11-21T12:41:00-06:00", "wos": ["w"], "result": "conflict",
        "reason": "conflict in a.py, b.py",
    }, id="conflict"),
    pytest.param("stale", {
        "time": "2026-11-21T12:41:00-06:00", "wos": ["w"], "result": "set aside",
        "reason": "no current Stage 2 or Stage 3 record; moved to queue-stale",
    }, id="stale-record"),
    pytest.param("missing", {
        "time": "2026-11-21T12:41:00-06:00", "wos": ["w"], "result": "set aside",
        "reason": "names work orders with no record; moved to queue-stale",
    }, id="missing-work-order"),
    pytest.param("unreadable", {
        "time": "2026-11-21T12:41:00-06:00", "wos": ["(unreadable entry)"], "result": "set aside",
        "reason": "cannot be read as a queue entry; moved to queue-stale",
    }, id="unreadable-entry"),
    pytest.param("review", {
        "time": "2026-11-21T12:41:00-06:00", "wos": ["w"], "result": "review findings",
        "reason": "Stage 3 findings by Kong", "findings": ["F-1"],
    }, id="review-findings"),
])
def test_removed_queue_entry_is_logged(tmp_path, monkeypatch, removal, expected):
    (tmp_path / "wo").mkdir()
    (tmp_path / "queue").mkdir()
    team = SimpleNamespace(dir=tmp_path, repo=tmp_path, lab=False, integration="integration",
                           landing="landing", c=lambda key, default: default, notify=Mock())
    team.wo_file = cl.Team.wo_file.__get__(team)
    team.wo = cl.Team.wo.__get__(team)
    team.save_wo = cl.Team.save_wo.__get__(team)
    team.log = cl.Team.log.__get__(team)
    monkeypatch.setattr(cl, "now", lambda: "2026-11-21T12:41:00-06:00")
    monkeypatch.setenv("CODETEAM_SESSION", "Coord-land")
    team.log({"result": "prior landing"})
    rec = {"wo": "w", "zone": "land", "queued": True}
    if removal != "missing":
        team.save_wo(rec)
    entry = tmp_path / "queue" / "2026-w.json"
    entry.write_text(json.dumps({"wo": "w", "wos": ["w"], "tip": "tip", "base": "base", "zones": ["land"]}))
    if removal == "unreadable":
        entry.write_text("{not json")

    if removal.startswith("cancel"):
        reason = "superseded by w2" if removal == "cancel-reason" else None
        cl.cmd_land_cancel(team, SimpleNamespace(wo="w", reason=reason))
    elif removal == "conflict":
        cl.landing_conflict(team, entry, [rec], ["a.py", "b.py"], "w", [])
    elif removal == "review":
        cl.send_review_back(team, {"wo": "w", "zone": "Z"}, [{"id": "F-1", "where": "a.py:1", "what": "x"}], "Kong")
    else:
        cl.prune_queue(team)

    assert not entry.exists()
    assert json.loads((tmp_path / "landed.log").read_text().splitlines()[-1]) == expected


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q"]))
