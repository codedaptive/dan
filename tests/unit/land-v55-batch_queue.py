"""The batch queue is ordered by approval, then change ID."""
import importlib
import json
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

setup = importlib.import_module("land-v55-setup")

cl = setup.load_entry("cl_batch_queue", env={"SSH_AUTH_SOCK": "/tmp/test-agent.sock"})


def queue_team(tmp_path, monkeypatch, squashes, approvals, holds=None, sets=None):
    """A team with the given squashes, approvals, holds and landing sets."""
    team = SimpleNamespace(root=tmp_path, dir=tmp_path / "team")
    team.dir.mkdir()
    if holds:
        (team.dir / "v55-holds.json").write_text(json.dumps(holds))
    if sets:
        (team.dir / "v55-sets.json").write_text(json.dumps(sets))
        monkeypatch.setattr(cl.codeteam_jj, "history", lambda: "jj")
    for zone in squashes:
        (team.root / "zwt" / zone).mkdir(parents=True)
    monkeypatch.setattr(cl, "v55_zones", lambda team: [*squashes, "absent"])
    monkeypatch.setattr(cl, "zone_squash", Mock(side_effect=lambda team, zone, cfg: (squashes[zone] or (None,))[0]))
    monkeypatch.setattr(cl, "zone_squash_commit", Mock(side_effect=lambda team, zone, cfg: (squashes[zone] or (None, None))[1]))
    monkeypatch.setattr(cl, "approval_record", Mock(side_effect=lambda team, zone, commit: (
        {"approved": approvals[zone]} if zone in approvals and commit == squashes[zone][1] else None)))
    return team


@pytest.mark.parametrize("holds, sets, expected", [
    pytest.param({}, {}, [("A", "z3"), ("B", "z2"), ("Z", "z1")], id="approved"),
    pytest.param({"B": {"zone": "z2", "by": "operator", "at": "2026-01-01T00:00:00Z", "because": "pause"}},
                 {}, [("A", "z3"), ("Z", "z1")], id="held-one"),
    pytest.param({"B": {"zone": "z2", "by": "operator", "at": "2026-01-01T00:00:00Z", "because": "pause"}},
                 {"S": {"members": [{"zone": "z1", "wo": "w1"}, {"zone": "z2", "wo": "w2"}]}},
                 [("A", "z3")], id="held-set"),
])
def test_approved_squashes_sorted_by_approval_and_id_excluding_missing_folders_and_approvals(
        tmp_path, monkeypatch, holds, sets, expected):
    team = queue_team(tmp_path, monkeypatch,
                      {"z1": ("Z", "c1"), "z2": ("B", "c2"), "z3": ("A", "c3"), "z4": ("N", "c4"), "z5": None,
                       "z6": ("D", None)},
                      {"z1": "2026-01-02T00:00:00Z", "z2": "2026-01-01T00:00:00Z", "z3": "2026-01-01T00:00:00Z",
                       "z6": "2026-01-01T00:00:00Z"}, holds, sets)
    assert list(cl.batch_queue(team, Path("/cfg")).items()) == expected
    assert all(call.args[1] != "absent" for call in cl.zone_squash.call_args_list)


@pytest.mark.parametrize("a, y", [
    pytest.param("2026-01-03T00:00:00Z", "2026-01-01T00:00:00Z", id="approval-before-id"),
    pytest.param("2026-01-01T06:00:00+00:00", "2026-01-01T10:00:00+05:00", id="utc-offsets"),
])
def test_approval_time_orders_squashes(tmp_path, monkeypatch, a, y):
    team = queue_team(tmp_path, monkeypatch, {"z1": ("A", "c1"), "z2": ("Y", "c2")}, {"z1": a, "z2": y})
    assert list(cl.batch_queue(team, Path("/cfg")).items()) == [("Y", "z2"), ("A", "z1")]


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-q"]))
