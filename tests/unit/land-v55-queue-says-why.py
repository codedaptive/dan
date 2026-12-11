import importlib
import json
import os
import sys
from types import SimpleNamespace

import pytest

setup = importlib.import_module("land-v55-setup")
cl = setup.load_entry("cl_queue_says_why")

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


@pytest.mark.parametrize("rows,waiting_on,stage_team,expected", [
    pytest.param([("w", "pending", None, "Kong", "2026-11-19T00:41:00-06:00")], None, None,
                 "01-w  prio 1  2026  w  waits: Kong's review, asked 11-19 00:41 (60 h)\n", id="review-hours"),
    pytest.param([("w", "pending", None, "Kong", "2026-11-21T11:56:00-06:00")], None, None,
                 "01-w  prio 1  2026  w  waits: Kong's review, asked 11-21 11:56 (45 min)\n", id="review-minutes"),
    pytest.param([("w1", "land", None, None, None), ("w2", "land", None, None, None)], None, None,
                 "01-w1  prio 1  2026  w1  waits: its turn (reviewed, 0 ahead)\n"
                 "02-w2  prio 1  2026  w2  waits: its turn (reviewed, 1 ahead)\n", id="turn"),
    pytest.param([("w", "land", {"by": "Orc-Moot", "at": "2026-11-21T12:18:00-06:00",
                                  "because": "quiet window for aimodel"}, None, None)], None, None,
                 "01-w  prio 1  HELD 2026  w  waits: held by Orc-Moot 11-21 12:18: quiet window for aimodel\n", id="held-reason"),
    pytest.param([("w", "land", True, None, None)], None, None,
                 "01-w  prio 1  HELD 2026  w  waits: held, no reason recorded\n", id="held-legacy"),
    pytest.param([("w", "findings", None, None, None)], None, None,
                 "01-w  prio 1  2026  w  waits: review findings\n", id="review-value"),
    pytest.param(READY, None, "no-team", "01-w  prio 1  2026  w  waits: the batch now running\n", id="running-no-team"),
    pytest.param(READY, None, "own", "01-w  prio 1  2026  w  waits: the batch now running\n", id="running-own-team"),
    pytest.param(READY, None, "/elsewhere/other-team.toml",
                 "01-w  prio 1  2026  w  waits: its turn (reviewed, 0 ahead)\n", id="running-other-team"),
    pytest.param(PENDING, "Kong", None, FILTERED, id="filter"),
    pytest.param(PENDING, "kong", None, FILTERED, id="filter-case"),
    pytest.param(READY, "Kong", None, "nothing waits on Kong\n", id="filter-empty"),
])
def test_cmd_queue(tmp_path, monkeypatch, capsys, rows, waiting_on, stage_team, expected):
    team = setup.FakeTeam(cl, tmp_path)
    team.manifest = tmp_path / "team.toml"
    setup.enqueue(team, rows)
    monkeypatch.setattr(cl, "now", lambda: "2026-11-21T12:41:00-06:00")
    monkeypatch.setenv("CODETEAM_QUEUE_DIR", str(tmp_path / "run" / "queue"))
    if stage_team is not None:
        stages = tmp_path / "run" / "restart" / "stages"
        stages.mkdir(parents=True)
        record = {"stage": "Stage 2", "name": "integration step of w, other-wo",
                  "pid": os.getpid(), "started": "2026-11-21T12:00:00-06:00"}
        if stage_team != "no-team":
            record["team"] = str(team.manifest) if stage_team == "own" else stage_team
        (stages / "1-1.json").write_text(json.dumps(record))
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
    team = setup.FakeTeam(cl, tmp_path)
    setup.enqueue(team, [("w", "land", initial, None, None)])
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


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q"]))
