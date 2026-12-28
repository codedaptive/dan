# codechi:test zut
import json
from datetime import UTC
from pathlib import Path
from types import SimpleNamespace

import pytest

from dan.fakes.mailstore import FakeMailStore
from dan.patrol import findings as patrol
from dan.patrol.queue_refusals import REFUSAL_FRESH_MIN, queue_refusals
from dan.testing.patrol import patrol_inputs

NOW = 2_000_000_000.0
GUARD = "v55 guard: landing queue stopped: integration is at abc123, recorded def456"
PREPARE = "prepare failed in /t/land/work: fatal: bad object"


@pytest.mark.parametrize("text, age, expected", [
    pytest.param(GUARD, 5, ["LANDING REFUSED: v55 guard: landing queue stopped: integration is at abc123, recorded def456"], id="guard"),
    pytest.param(PREPARE, 5, ["LANDING REFUSED: prepare failed in /t/land/work: fatal: bad object"], id="prepare"),
    pytest.param(GUARD + "\n\n\n", 5, ["LANDING REFUSED: v55 guard: landing queue stopped: integration is at abc123, recorded def456"], id="trailing-blanks"),
    pytest.param(GUARD + "\nzone/loop: moved\n", 5, [], id="earlier-refusal"),
    pytest.param("a queue entry without current Stage 2/3 records", 5, [], id="one-x-marker"),
    pytest.param(GUARD, 59, ["LANDING REFUSED: v55 guard: landing queue stopped: integration is at abc123, recorded def456"], id="59-minutes"),
    pytest.param(GUARD, 60, [], id="60-minutes"),
    pytest.param(None, 0, [], id="missing-log"),
])
def test_queue_refusals(text, age, expected):
    land = Path("/team/land")
    ports = patrol_inputs(land, now=NOW)
    if text is not None:
        log = land / "queue-run.log"
        ports.files.write_text(log, text)
        timestamp = int((NOW - age * 60) * 1_000_000_000)
        ports.files.set_times_ns(log, timestamp, timestamp)
    assert REFUSAL_FRESH_MIN == 60
    assert queue_refusals(ports.files, land, NOW) == expected


@pytest.mark.parametrize("kind, expected", [
    pytest.param("guard", "LANDING REFUSED: v55 guard: landing queue stopped: integration is at abc123, recorded def456", id="queue-refusal"),
    pytest.param("rebased", "alpha: REBASED wo-r 3+ times", id="rebased"),
    pytest.param("held", "HELD ON PURPOSE: wo-h (alpha, since 2033-05-18 01:02): waits for Bob", id="held"),
])
def test_findings(kind, expected):
    root = Path("/nonexistent-root")
    team = SimpleNamespace(t=SimpleNamespace(root=root, lab=False, m={}), dir=root,
                           manifest="fake.toml", team_json=lambda: {"lanes": {"alpha": {}}},
                           held=lambda k: False)
    ports = patrol_inputs(root / "land/wo", now=NOW)
    store = FakeMailStore(ports.clock, zone=UTC)
    if kind == "guard":
        log = root / "land/queue-run.log"
        ports.files.write_text(log, GUARD)
        timestamp = int((NOW - 300) * 1_000_000_000)
        ports.files.set_times_ns(log, timestamp, timestamp)
    else:
        tree = root / "tree"
        ports.files.ensure_folder(tree)
        if kind == "rebased":
            record = {"wo": "wo-r", "zone": "alpha", "tree": str(tree), "rebases": 3}
        else:
            record = {"wo": "wo-h", "zone": "alpha", "tree": str(tree),
                      "held": {"because": "waits for Bob", "at": "2033-05-18T01:02:03"}}
        ports.files.write_text(root / "land/wo" / (record["wo"] + ".json"), json.dumps(record))
    assert expected in patrol.findings(ports, team, {}, {}, store, NOW)
