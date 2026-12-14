"""Unit tests for how stalled-wait detection's patrol adapter (codeteam2.patrol_stalled_waits) reads lane ledgers
and review sets."""
import datetime as dt
import sys
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from codeteam2.patrol_stalled_waits import _sets, patrol_stalled_waits  # noqa: E402
from codeteam2.program import v1  # noqa: E402


NOW = 1_000_000.0
RECORDS = [
    {"wo": "A", "zone": "z", "tree": "/trees/A"},
    {"wo": "B", "zone": "z", "tree": "/trees/B"},
]


def _evidence_glue(records, lanes, held, texts, rows=(), activity=NOW - 12 * 3600):
    with mock.patch.object(Path, "is_dir", return_value=True), \
            mock.patch.object(Path, "stat", side_effect=FileNotFoundError), \
            mock.patch.object(v1, "landing", return_value=True), \
            mock.patch.object(v1, "lane_ledger_dir", side_effect=lambda t, n, r: Path("/ledger") / n), \
            mock.patch.object(v1, "_someone_inside", return_value=False), \
            mock.patch.object(v1, "_last_activity", return_value=activity), \
            mock.patch("codeteam2.patrol_stalled_waits._read_text",
                       side_effect=lambda path: texts.get(path.parent.name, "")), \
            mock.patch("codeteam2.patrol_stalled_waits._review_rows", return_value=list(rows)), \
            mock.patch("codeteam2.patrol_stalled_waits._commit_time", return_value=NOW - 12 * 3600):
        return patrol_stalled_waits(SimpleNamespace(root=Path("/team")), lanes, records, held, frozenset(), NOW, {})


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
    with mock.patch("codeteam2.patrol_stalled_waits._review_rows", return_value=rows):
        assert _sets(Path("/team/land"), {"A", "B"}) == [(["B", "A"], NOW - 10 * 3600, {"B"})]
    lines = _evidence_glue(RECORDS, {"z": {}}, frozenset(), {}, rows)

    assert len(lines) == 1
    assert lines[0].startswith("z: STALLED WAIT on B:")
    assert "A wait for it" in lines[0]
    assert "closed" not in lines[0]
