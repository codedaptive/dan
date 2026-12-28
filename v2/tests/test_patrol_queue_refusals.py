# codechi:test zut
from pathlib import Path

import pytest

from dan.patrol.queue_refusals import queue_refusals
from dan.testing.patrol import patrol_inputs

NOW = 2_000_000_000.0
GUARD = "v55 guard: landing queue stopped: integration is at abc123, recorded def456"


@pytest.mark.parametrize("text, age, stopped, expected", [
    pytest.param(GUARD, 5, False, ["LANDING REFUSED: v55 guard: landing queue stopped: integration is at abc123, recorded def456"], id="guard"),
    pytest.param(GUARD + "\n\n\n", 5, False, ["LANDING REFUSED: v55 guard: landing queue stopped: integration is at abc123, recorded def456"], id="trailing-blanks"),
    pytest.param(GUARD + "\nzone/loop: moved\n", 5, False, [], id="earlier-refusal"),
    pytest.param("a queue entry without current Stage 2/3 records", 5, False, [], id="one-x-marker"),
    pytest.param(GUARD, 59, False, ["LANDING REFUSED: v55 guard: landing queue stopped: integration is at abc123, recorded def456"], id="59-minutes"),
    pytest.param(GUARD, 60, False, [], id="60-minutes"),
    pytest.param(None, 0, False, [], id="missing-log"),
    pytest.param(GUARD + "\nkept /t/wo/loop/x: no open work order names it, and it holds a.txt\n", 180, True,
                 ["LANDING REFUSED: v55 guard: landing queue stopped: integration is at abc123, recorded def456"], id="stopped-old-followed"),
    pytest.param(GUARD, 5, True,
                 ["LANDING REFUSED: v55 guard: landing queue stopped: integration is at abc123, recorded def456"], id="stopped-fresh-last"),
    pytest.param(GUARD, 180, False, [], id="not-stopped-old-last"),
])
def test_queue_refusals(text, age, stopped, expected):
    land = Path("/team/land")
    ports = patrol_inputs(land, now=NOW)
    if stopped:
        ports.files.write_text(land / "v55-stopped.json", "{}")
    if text is not None:
        log = land / "queue-run.log"
        ports.files.write_text(log, text)
        timestamp = int((NOW - age * 60) * 1_000_000_000)
        ports.files.set_times_ns(log, timestamp, timestamp)
    assert queue_refusals(ports.files, land, NOW) == expected
