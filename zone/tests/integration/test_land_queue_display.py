# codechi:test zit
"""Queue display and pending-review filtering on the shared files fake."""
import json
from datetime import datetime
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from dan.landing.queue.display import (
    cmd_queue,
)
from dan.landing.queue import display as queue_display
from dan.landing.queue import entries as queue_entries
from dan.testing.landing_jobs import isolate
from dan.testing.landing_queue import queue_ports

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


@pytest.mark.parametrize("rows,waiting_on,expected", [
    pytest.param([("w", "pending", None, "Kong", "2026-11-19T00:41:00-06:00")], None,
                 "01-w  prio 1  2026  w  waits: Kong's review, asked 11-19 00:41 (60 h)\n", id="review-hours"),
    pytest.param([("w", "pending", None, "Kong", "2026-11-21T11:56:00-06:00")], None,
                 "01-w  prio 1  2026  w  waits: Kong's review, asked 11-21 11:56 (45 min)\n", id="review-minutes"),
    pytest.param([("w1", "land", None, None, None), ("w2", "land", None, None, None)], None,
                 "01-w1  prio 1  2026  w1  waits: its turn (reviewed, 0 ahead)\n"
                 "02-w2  prio 1  2026  w2  waits: its turn (reviewed, 1 ahead)\n", id="turn"),
    pytest.param([("w", "land", {"by": "Orc-Moot", "at": "2026-11-21T12:18:00-06:00",
                                  "because": "quiet window for aimodel"}, None, None)], None,
                 "01-w  prio 1  HELD 2026  w  waits: held by Orc-Moot 11-21 12:18: quiet window for aimodel\n", id="held-reason"),
    pytest.param([("w", "land", True, None, None)], None,
                 "01-w  prio 1  HELD 2026  w  waits: held, no reason recorded\n", id="held-legacy"),
    pytest.param([("w", "findings", None, None, None)], None,
                 "01-w  prio 1  2026  w  waits: review findings\n", id="review-value"),
    pytest.param(PENDING, "Kong", FILTERED, id="filter"),
    pytest.param(PENDING, "kong", FILTERED, id="filter-case"),
    pytest.param(READY, "Kong", "nothing waits on Kong\n", id="filter-empty"),
])
def test_cmd_queue(capsys, rows, waiting_on, expected):
    team = SimpleNamespace(dir=Path("/land"), manifest=Path("/team.toml"))
    ports = queue_ports(team.dir / "queue", team.dir / "reviews")
    for number, (wo, review, hold, reviewer, requested) in enumerate(rows, 1):
        entry = {"wo": wo, "wos": [wo], "tip": "abc", "base": "b", "zones": ["Z"],
                 "review": review, "queued": "2026"}
        if hold is not None:
            entry["hold"] = hold
        ports.files.write_text(team.dir / "queue" / f"{number:02}-{wo}.json", json.dumps(entry))
        if reviewer:
            record = {"requested": requested, "reviewers": {reviewer: "pending"}}
            ports.files.write_text(team.dir / "reviews" / f"{wo}.json", json.dumps(record))

    def stamp(iso):
        return datetime.fromisoformat(iso).strftime("%m-%d %H:%M")

    ports.now = lambda: "2026-11-21T12:41:00-06:00"
    ports.hold_stamp = stamp
    ports.all_findings = lambda _: []
    ports.running_batch_wos = lambda _: set()
    ports.held_squash_rows = lambda _: []
    ports.prune_queue = Mock()
    cmd_queue(team, SimpleNamespace(waiting_on=waiting_on), ports=ports)
    assert capsys.readouterr().out == expected


@pytest.fixture(autouse=True)
def isolate_jobs(monkeypatch):
    isolate(monkeypatch, queue_display, 'now', 'prune_queue', 'running_batch_wos')
    isolate(monkeypatch, queue_entries, 'all_findings')


@pytest.mark.parametrize("legacy", [False, True])
def test_batch_waits_follow_the_manifest_for_identical_order_names(legacy):
    ports = queue_ports()
    ports.running_batch_wos = lambda manifest: {"same-order"} if legacy or manifest == "/A.toml" else set()
    ports.all_findings = lambda team: []
    row = dict(wo="same-order", wos=["same-order"], review="land", queued="now")
    waits = []
    for name in ("A", "B"):
        team = SimpleNamespace(dir=Path("/") / name, manifest=Path(f"/{name}.toml"))
        rows = queue_display.queue_rows(team, {team.dir / "same.json": row}, ports=ports)
        waits.append(rows[0][1]["text"])
    assert waits == ["the batch now running", "the batch now running" if legacy else "its turn (reviewed, 0 ahead)"]
