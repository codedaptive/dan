"""The batch queue is ordered by approval, then change ID."""
import importlib
import json
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

setup = importlib.import_module("land-v55-setup")

cl = setup.load_entry("cl_batch_queue", env={"SSH_AUTH_SOCK": "/tmp/test-agent.sock"})


def queue_team(tmp_path, monkeypatch, squashes, approvals, holds=None):
    """A team with the given squashes, approvals and holds."""
    team = SimpleNamespace(root=tmp_path, dir=tmp_path / "team", repo=tmp_path)
    team.dir.mkdir()
    if holds:
        (team.dir / "v55-holds.json").write_text(json.dumps(holds))
    for zone in squashes:
        (team.root / "zwt" / zone).mkdir(parents=True)
    monkeypatch.setattr(cl, "v55_zones", lambda team: [*squashes, "absent"])
    monkeypatch.setattr(cl, "zone_squash", Mock(side_effect=lambda team, zone: (squashes.get(zone) or (None,))[0]))
    monkeypatch.setattr(cl, "zone_squash_commit", Mock(side_effect=lambda team, zone: (squashes[zone] or (None, None))[1]))
    monkeypatch.setattr(cl, "squash_wos", lambda folder, commit: [f"w{commit[1:]}"])
    monkeypatch.setattr(cl, "approval_record", Mock(side_effect=lambda team, zone, commit: (
        {"commit_id": approvals[zone][0], "approved": approvals[zone][1]} if zone in approvals else None)))
    monkeypatch.setattr(cl, "made_after_approval", Mock(return_value=True), raising=False)
    monkeypatch.setattr(cl, "kept_approval", Mock(return_value=("re-record", "older")))
    return team


@pytest.mark.parametrize("holds, approved_z2, forward, expected", [
    pytest.param({}, "c2", True, [("A", "z3"), ("B", "z2"), ("Z", "z1")], id="approved"),
    pytest.param({"B": {"zone": "z2", "by": "operator", "at": "2026-01-01T00:00:00Z", "because": "pause"}},
                 "c2", True, [("A", "z3"), ("Z", "z1")], id="held-one"),
    pytest.param({}, "newer", False, [("A", "z3"), ("Z", "z1")], id="backward-not-queued"),
    pytest.param({}, "newer", None, [("A", "z3"), ("Z", "z1")], id="unreadable-not-queued"),
    pytest.param({}, "older", True, [("A", "z3"), ("B", "z2"), ("Z", "z1")], id="forward-queued"),
])
def test_approved_squashes_sorted_by_approval_and_id_excluding_missing_squashes_and_approvals(
        tmp_path, monkeypatch, holds, approved_z2, forward, expected):
    team = queue_team(tmp_path, monkeypatch,
                      {"z1": ("Z", "c1"), "z2": ("B", "c2"), "z3": ("A", "c3"), "z4": ("N", "c4"), "z5": None,
                       "z6": ("D", None)},
                      {"z1": ("c1", "2026-01-02T00:00:00Z"), "z2": (approved_z2, "2026-01-01T00:00:00Z"),
                       "z3": ("c3", "2026-01-01T00:00:00Z"), "z6": ("c6", "2026-01-01T00:00:00Z")}, holds)
    cl.made_after_approval.return_value = forward
    assert list(cl.batch_queue(team).items()) == expected


@pytest.mark.parametrize("a, y", [
    pytest.param("2026-01-03T00:00:00Z", "2026-01-01T00:00:00Z", id="approval-before-id"),
    pytest.param("2026-01-01T06:00:00+00:00", "2026-01-01T10:00:00+05:00", id="utc-offsets"),
])
def test_approval_time_orders_squashes(tmp_path, monkeypatch, a, y):
    team = queue_team(tmp_path, monkeypatch, {"z1": ("A", "c1"), "z2": ("Y", "c2")},
                      {"z1": ("c1", a), "z2": ("c2", y)})
    assert list(cl.batch_queue(team).items()) == [("Y", "z2"), ("A", "z1")]


@pytest.mark.parametrize("case, expected", [
    ("ready", [("C", "c"), ("B", "b"), ("A", "a")]),
    ("unapproved", [("C", "c")]),
    ("held", [("C", "c")]),
    ("released", [("C", "c"), ("B", "b"), ("A", "a")]),
    ("no-set", [("A", "a"), ("C", "c"), ("B", "b")]),
])
def test_batch_queue_named_set(tmp_path, monkeypatch, case, expected):
    holds = {"A": {"zone": "a", "because": "pause"}} if case in ("held", "released") else {}
    approvals = {"a": ("ca", "2026-01-01T00:00:01+00:00"),
                 "c": ("cc", "2026-01-01T00:00:02+00:00"),
                 "b": ("cb", "2026-01-01T00:00:03+00:00")}
    if case == "unapproved":
        del approvals["b"]
    team = queue_team(tmp_path, monkeypatch, {"a": ("A", "ca"), "b": ("B", "cb"),
                                             "c": ("C", "cc")}, approvals, holds)
    if case != "no-set":
        (team.dir / cl.SETS_FILE).write_text(json.dumps({"pair": {
            "members": [{"zone": "b", "wo": "wb"}, {"zone": "a", "wo": "wa"}],
            "named": "2025-12-01T00:00:00+00:00", "squashed": {}, "g4": {}}}))
    if case == "released":
        (team.dir / "v55-holds.json").write_text("{}")
    try:
        result = list(cl.batch_queue(team).items())
    except SystemExit as exc:
        pytest.fail(f"batch queue exited {exc.code}, expected {expected}")
    assert result == expected


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-q"]))
