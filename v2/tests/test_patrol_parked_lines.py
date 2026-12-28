# codechi:test zut
import json
from pathlib import Path

import pytest

from dan.patrol.parked_lines import parked_lines
from dan.testing.patrol import patrol_inputs


HELD = [
    {"wo": "wo-b", "zone": "beta", "held": {"at": "2033-05-18T01:02:03", "because": "waits for Bob"}},
    {"wo": "wo-a", "zone": "alpha", "held": {"at": "2033-05-17T23:59:00", "because": "R-12"}},
    {"wo": "wo-c", "zone": "gamma"},
]


@pytest.mark.parametrize("records,previous,expected,saved", [
    pytest.param(
        HELD, None,
        ["HELD ON PURPOSE: wo-a (alpha, since 2033-05-17 23:59): R-12; "
         "wo-b (beta, since 2033-05-18 01:02): waits for Bob"],
        {"at": 1800000000, "lines": ["HELD ON PURPOSE: wo-a (alpha, since 2033-05-17 23:59): R-12; "
                                      "wo-b (beta, since 2033-05-18 01:02): waits for Bob"]},
        id="first-report-sorts-held",
    ),
    pytest.param(
        HELD, {"at": 1799996400, "lines": ["previous"]}, [],
        {"at": 1799996400, "lines": ["previous"]}, id="within-one-day",
    ),
    pytest.param(
        HELD, {"at": 1799910000, "lines": ["previous"]},
        ["HELD ON PURPOSE: wo-a (alpha, since 2033-05-17 23:59): R-12; "
         "wo-b (beta, since 2033-05-18 01:02): waits for Bob"],
        {"at": 1800000000, "lines": ["HELD ON PURPOSE: wo-a (alpha, since 2033-05-17 23:59): R-12; "
                                      "wo-b (beta, since 2033-05-18 01:02): waits for Bob"]},
        id="after-one-day",
    ),
    pytest.param(
        HELD, {"at": 1799913600, "lines": ["previous"]},
        ["HELD ON PURPOSE: wo-a (alpha, since 2033-05-17 23:59): R-12; "
         "wo-b (beta, since 2033-05-18 01:02): waits for Bob"],
        {"at": 1800000000, "lines": ["HELD ON PURPOSE: wo-a (alpha, since 2033-05-17 23:59): R-12; "
                                      "wo-b (beta, since 2033-05-18 01:02): waits for Bob"]},
        id="exactly-one-day",
    ),
    pytest.param(
        [{"wo": "wo-a", "zone": "alpha", "held": {"at": "2033-05-17T23:59:00", "because": "DEAD LEAD in loop"}}],
        None, ["HELD ON PURPOSE: wo-a (alpha, since 2033-05-17 23:59): dead lead in loop"],
        {"at": 1800000000, "lines": ["HELD ON PURPOSE: wo-a (alpha, since 2033-05-17 23:59): dead lead in loop"]},
        id="quiet-dead-lead",
    ),
    pytest.param(
        [{"wo": "wo-a", "zone": "alpha", "held": {"at": "2033-05-17T23:59:00", "because": "TEAM IDLE WITH WORK"}}],
        None, ["HELD ON PURPOSE: wo-a (alpha, since 2033-05-17 23:59): team idle with work"],
        {"at": 1800000000, "lines": ["HELD ON PURPOSE: wo-a (alpha, since 2033-05-17 23:59): team idle with work"]},
        id="quiet-longest-wake-first",
    ),
    pytest.param([{"wo": "wo-c", "zone": "gamma"}], None, [], None, id="no-held-record"),
])
def test_parked_lines(records, previous, expected, saved):
    root = Path("/team")
    ports = patrol_inputs(root, now=1800000000)
    path = root / "parked.json"
    if previous is not None:
        ports.files.write_text(path, json.dumps(previous))

    assert parked_lines(ports.files, ports.clock, root, records, 1800000000) == expected
    if saved is None:
        assert not ports.files.exists(path)
    else:
        assert json.loads(ports.files.read_text(path)) == saved
