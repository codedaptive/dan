# codechi:test rit
"""Unit tests for how stalled-wait detection's patrol adapter (dan.patrol.patrol_stalled_waits) reads lane
ledgers."""
from dan.patrol.patrol_stalled_waits import patrol_stalled_waits
from dan.testing.patrol import wait_evidence

NOW = 1_000_000.0
RECORDS = [
    {"wo": "A", "zone": "z", "tree": "/trees/A"},
    {"wo": "B", "zone": "z", "tree": "/trees/B"},
]


def _evidence_glue(records, lanes, held, texts, activity=NOW - 12 * 3600):
    ports, team = wait_evidence(records, texts, NOW, activity)
    return patrol_stalled_waits(ports, team, lanes, records, held, NOW, {})


def test_evidence_glue_ignores_held_lane_ledger():
    lines = _evidence_glue(RECORDS, {"z": {}, "held": {}}, frozenset({"held"}),
                           {"held": "A · waits for B · -\n"})

    assert lines == []


def test_evidence_glue_reads_unheld_lane_ledger():
    lines = _evidence_glue(RECORDS, {"z": {}, "held": {}}, frozenset(),
                           {"held": "A · waits for B · -\n"})

    assert len(lines) == 1
    assert lines[0].startswith("z: STALLED WAIT on B:")


def test_evidence_glue_excludes_records_from_held_lanes():
    records = [RECORDS[0], {**RECORDS[1], "zone": "held"}]
    lines = _evidence_glue(records, {"z": {}, "held": {}}, frozenset({"held"}),
                           {"z": "A · waits for B · -\n"})

    assert lines == []


def test_evidence_glue_excludes_non_waiting_ledger_stage():
    lines = _evidence_glue(RECORDS, {"z": {}}, frozenset(), {"z": "A · building B · -\n"})

    assert lines == []


def test_guard_two_part_ledger_row_is_ignored():
    lines = _evidence_glue(RECORDS, {"z": {}}, frozenset(), {"z": "A · waits for B\n"},
                           activity=NOW - 5 * 3600)

    assert lines == []
