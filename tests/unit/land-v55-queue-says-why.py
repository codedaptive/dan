import importlib
import json
import os
from types import SimpleNamespace

import pytest

setup = importlib.import_module("land-v55-setup")
cl = setup.load_entry("cl_queue_says_why")


class FakeTeam:
    wo_file = cl.Team.wo_file
    wo = cl.Team.wo
    save_wo = cl.Team.save_wo

    def __init__(self, path):
        self.dir = path
        self.repo = path
        for folder in ("wo", "queue", "reviews", "findings"):
            (path / folder).mkdir()


def enqueue(team, rows):
    for number, (wo, review, hold, reviewer, requested) in enumerate(rows, 1):
        team.save_wo({"wo": wo, "zone": "Z", "tree": "/x", "base": "b"})
        entry = {"wo": wo, "wos": [wo], "tip": "abc", "base": "b", "zones": ["Z"],
                 "review": review, "queued": "2026"}
        if hold is not None:
            entry["hold"] = hold
        (team.dir / "queue" / f"{number:02}-{wo}.json").write_text(json.dumps(entry))
        if reviewer:
            record = {"stage": 3, "wo": wo, "requested": requested,
                      "reviewers": {reviewer: "pending"}, "state": "pending"}
            (team.dir / "reviews" / f"{wo}.json").write_text(json.dumps(record))


READY = [("w", "land", None, None, None)]
PENDING = [
    ("wA", "pending", None, "Kong", "2026-11-20T10:00:00-06:00"),
    ("wB", "pending", None, "Kong", "2026-11-19T09:00:00-06:00"),
    ("wC", "pending", None, "Adams", "2026-11-18T09:00:00-06:00"),
    ("wD", "land", None, None, None),
]
FILTERED = (
    "02-wB  prio 1  2026  wB  waits: Kong's review, asked 11-19 09:00 (51 h)\n"
    "01-wA  prio 1  2026  wA  waits: Kong's review, asked 11-20 10:00 (26 h)\n"
)


@pytest.mark.parametrize("rows,waiting_on,running,expected", [
    pytest.param([("w", "pending", None, "Kong", "2026-11-19T00:41:00-06:00")], None, False,
                 "01-w  prio 1  2026  w  waits: Kong's review, asked 11-19 00:41 (60 h)\n", id="review-hours"),
    pytest.param([("w", "pending", None, "Kong", "2026-11-21T11:56:00-06:00")], None, False,
                 "01-w  prio 1  2026  w  waits: Kong's review, asked 11-21 11:56 (45 min)\n", id="review-minutes"),
    pytest.param([("w1", "land", None, None, None), ("w2", "land", None, None, None)], None, False,
                 "01-w1  prio 1  2026  w1  waits: its turn (reviewed, 0 ahead)\n"
                 "02-w2  prio 1  2026  w2  waits: its turn (reviewed, 1 ahead)\n", id="turn"),
    pytest.param([("w", "land", {"by": "Orc-Moot", "at": "2026-11-21T12:18:00-06:00",
                                  "because": "quiet window for aimodel"}, None, None)], None, False,
                 "01-w  prio 1  HELD 2026  w  waits: held by Orc-Moot 11-21 12:18: quiet window for aimodel\n", id="held-reason"),
    pytest.param([("w", "land", True, None, None)], None, False,
                 "01-w  prio 1  HELD 2026  w  waits: held, no reason recorded\n", id="held-legacy"),
    pytest.param(READY, None, True, "01-w  prio 1  2026  w  waits: the batch now running\n", id="running"),
    pytest.param(PENDING, "Kong", False, FILTERED, id="filter"),
    pytest.param(PENDING, "kong", False, FILTERED, id="filter-case"),
    pytest.param(READY, "Kong", False, "nothing waits on Kong\n", id="filter-empty"),
])
def test_cmd_queue(tmp_path, monkeypatch, capsys, rows, waiting_on, running, expected):
    team = FakeTeam(tmp_path)
    enqueue(team, rows)
    monkeypatch.setattr(cl, "now", lambda: "2026-11-21T12:41:00-06:00")
    monkeypatch.setenv("CODETEAM_QUEUE_DIR", str(tmp_path / "run" / "queue"))
    if running:
        stages = tmp_path / "run" / "restart" / "stages"
        stages.mkdir(parents=True)
        (stages / "1-1.json").write_text(json.dumps({"stage": "Stage 2", "name": "integration step of w, other-wo",
                                                     "pid": os.getpid(), "started": "2026-11-21T12:00:00-06:00"}))
    cl.cmd_queue(team, SimpleNamespace(waiting_on=waiting_on))
    assert capsys.readouterr().out == expected


@pytest.mark.parametrize("because,release,initial,expected_hold,expected_out,exit_code", [
    pytest.param("quiet window", False, None,
                 {"by": "Orc-Moot", "at": "2026-11-21T12:41:00-06:00", "because": "quiet window"},
                 "w: held (quiet window)\n", None, id="hold"),
    pytest.param(None, True, {"by": "Orc-Moot", "at": "2026-11-21T12:18:00-06:00", "because": "quiet window"},
                 None, "w: released\n", None, id="release"),
    pytest.param(None, False, None, None, "", 2, id="reason-required"),
])
def test_cmd_land_hold(tmp_path, monkeypatch, capsys, because, release, initial, expected_hold, expected_out, exit_code):
    team = FakeTeam(tmp_path)
    enqueue(team, [("w", "land", initial, None, None)])
    path = team.dir / "queue" / "01-w.json"
    original = path.read_text()
    monkeypatch.setattr(cl, "now", lambda: "2026-11-21T12:41:00-06:00")
    monkeypatch.setenv("CODETEAM_SESSION", "Orc-Moot")
    args = SimpleNamespace(wo="w", because=because, release=release)
    if exit_code is not None:
        with pytest.raises(SystemExit) as exc:
            cl.cmd_land_hold(team, args)
        assert exc.value.code == exit_code
        captured = capsys.readouterr()
        assert "land-hold w --because" in captured.err
        assert "land-hold w --release" in captured.err
        assert path.read_text() == original
    else:
        cl.cmd_land_hold(team, args)
        captured = capsys.readouterr()
        entry = json.loads(path.read_text())
        if expected_hold is None:
            assert "hold" not in entry
        else:
            assert entry["hold"] == expected_hold
    assert captured.out == expected_out
