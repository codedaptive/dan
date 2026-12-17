# codechi:test rit
"""Unit tests for how stalled-wait detection's patrol adapter (dan.patrol.patrol_stalled_waits) reads lane ledgers
and review sets."""
import datetime as dt

from dan.patrol.patrol_stalled_waits import _sets, patrol_stalled_waits
from dan.testing.patrol import wait_evidence

NOW = 1_000_000.0
RECORDS = [
    {"wo": "A", "zone": "z", "tree": "/trees/A"},
    {"wo": "B", "zone": "z", "tree": "/trees/B"},
]


def _evidence_glue(records, lanes, held, texts, rows=(), activity=NOW - 12 * 3600):
    ports, team = wait_evidence(records, texts, rows, NOW, activity)
    return patrol_stalled_waits(ports, team, lanes, records, held, frozenset(), NOW, {})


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


def test_evidence_glue_uses_newest_request_for_duplicate_sets():
    newer = dt.datetime.fromtimestamp(NOW - 10 * 3600, dt.timezone.utc).isoformat()
    older = dt.datetime.fromtimestamp(NOW - 14 * 3600, dt.timezone.utc).isoformat()
    rows = [
        {"wo": "B", "state": "findings", "requested": newer, "with": [{"wo": "A"}]},
        {"wo": "A", "state": "land", "requested": older, "with": [{"wo": "B"}]},
    ]
    lines = _evidence_glue(RECORDS, {"z": {}}, frozenset(), {}, rows)

    assert len(lines) == 1
    assert lines[0].startswith("z: STALLED WAIT on B:")
    assert "A wait for it" in lines[0]


def test_evidence_glue_ignores_bad_and_unpaired_review_rows():
    requested = dt.datetime.fromtimestamp(NOW - 10 * 3600, dt.timezone.utc).isoformat()
    rows = [
        {"wo": "A", "state": "land", "requested": "not-a-date", "with": [{"wo": "B"}]},
        {"wo": "A", "state": "land", "requested": requested},
        {"wo": "B", "state": "findings", "requested": requested, "with": [{"wo": "A"}]},
    ]
    lines = _evidence_glue(RECORDS, {"z": {}}, frozenset(), {}, rows)

    assert len(lines) == 1
    assert lines[0].startswith("z: STALLED WAIT on B:")
    assert "A wait for it" in lines[0]


def test_guard_two_part_ledger_row_is_ignored():
    lines = _evidence_glue(RECORDS, {"z": {}}, frozenset(), {"z": "A · waits for B\n"},
                           activity=NOW - 5 * 3600)

    assert lines == []


def test_guard_review_set_ignores_non_dict_member():
    requested = dt.datetime.fromtimestamp(NOW - 10 * 3600, dt.timezone.utc).isoformat()
    rows = [{"wo": "B", "state": "findings", "requested": requested,
             "with": ["invalid", {"wo": "A", "zone": "z", "tip": "x"}]}]
    lines = _evidence_glue(RECORDS, {"z": {}}, frozenset(), {}, rows)

    assert len(lines) == 1
    assert lines[0].startswith("z: STALLED WAIT on B:")
    assert "A wait for it" in lines[0]


def test_sweep_closed_review_does_not_replace_open_set_request():
    records = [{"wo": name, "zone": "z", "tree": f"/trees/{name}"} for name in ("A", "B", "C", "D")]
    older = dt.datetime.fromtimestamp(NOW - 14 * 3600, dt.timezone.utc).isoformat()
    newer = dt.datetime.fromtimestamp(NOW - 10 * 3600, dt.timezone.utc).isoformat()
    rows = [
        {"wo": "B", "state": "findings", "requested": older, "with": [{"wo": "A"}]},
        {"wo": "closed", "state": "land", "requested": newer, "with": [{"wo": "A"}, {"wo": "B"}]},
        {"wo": "D", "state": "findings", "requested": newer, "with": [{"wo": "C"}]},
    ]
    lines = _evidence_glue(records, {"z": {}}, frozenset(), {}, rows)

    assert len(lines) == 1
    assert lines[0].startswith("z: STALLED WAIT on D:")
    assert "C wait for it" in lines[0]


def test_sweep_review_without_requested_keeps_valid_set():
    records = [{"wo": name, "zone": "z", "tree": f"/trees/{name}"} for name in ("A", "B", "C", "D")]
    requested = dt.datetime.fromtimestamp(NOW - 10 * 3600, dt.timezone.utc).isoformat()
    rows = [
        {"wo": "A", "state": "land", "with": [{"wo": "B"}]},
        {"wo": "D", "state": "findings", "requested": requested, "with": [{"wo": "C"}]},
    ]
    lines = _evidence_glue(records, {"z": {}}, frozenset(), {}, rows)

    assert len(lines) == 1
    assert lines[0].startswith("z: STALLED WAIT on D:")
    assert "C wait for it" in lines[0]


def test_sweep_review_with_numeric_requested_keeps_valid_set():
    records = [{"wo": name, "zone": "z", "tree": f"/trees/{name}"} for name in ("A", "B", "C", "D")]
    requested = dt.datetime.fromtimestamp(NOW - 10 * 3600, dt.timezone.utc).isoformat()
    rows = [
        {"wo": "A", "state": "land", "requested": 12345, "with": [{"wo": "B"}]},
        {"wo": "D", "state": "findings", "requested": requested, "with": [{"wo": "C"}]},
    ]
    lines = _evidence_glue(records, {"z": {}}, frozenset(), {}, rows)

    assert len(lines) == 1
    assert lines[0].startswith("z: STALLED WAIT on D:")
    assert "C wait for it" in lines[0]


def test_sweep_review_set_omits_closed_member():
    requested = dt.datetime.fromtimestamp(NOW - 10 * 3600, dt.timezone.utc).isoformat()
    rows = [{"wo": "B", "state": "findings", "requested": requested,
             "with": [{"wo": "A"}, {"wo": "closed"}]}]
    ports, team = wait_evidence([], {}, rows, NOW, 0)
    assert _sets(ports.files, team.root / "land", {"A", "B"}) == [(["B", "A"], NOW - 10 * 3600, {"B"})]
    lines = _evidence_glue(RECORDS, {"z": {}}, frozenset(), {}, rows)

    assert len(lines) == 1
    assert lines[0].startswith("z: STALLED WAIT on B:")
    assert "A wait for it" in lines[0]
    assert "closed" not in lines[0]
