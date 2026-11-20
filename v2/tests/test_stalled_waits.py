"""Unit tests for stalled-wait detection and its patrol adapter."""
import datetime as dt
import sys
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from codeteam2 import patrol  # noqa: E402
from codeteam2.stalled_waits import stalled_waits  # noqa: E402
from codeteam2.patrol_stalled_waits import _commit_time, patrol_stalled_waits  # noqa: E402
from codeteam2.team import v1  # noqa: E402


NOW = 1_000_000.0
RECORDS = [
    {"wo": "A", "zone": "z", "tree": "/trees/A"},
    {"wo": "B", "zone": "z", "tree": "/trees/B"},
]


def test_stalled_target_names_target_and_wakes_patrol():
    lines = stalled_waits(RECORDS, {"A": "waits for B"}, [],
                          lambda rec: (False, NOW - 5 * 3600, NOW - 5 * 3600), NOW)

    assert len(lines) == 1
    assert lines[0].startswith("z: STALLED WAIT on B:")
    assert "A wait for it" in lines[0]
    assert "STALLED WAIT on A" not in lines[0]
    assert any(w in lines[0] for w in patrol.WAKES)
    assert lines[0].endswith("Give it a lead, or tell the work waiting on it why it waits.")


def test_recent_activity_does_not_report_target():
    lines = stalled_waits(RECORDS, {"A": "waits for B"}, [],
                          lambda rec: (False, NOW - 30 * 60, NOW - 30 * 60), NOW)

    assert lines == []


def test_unjudgeable_target_is_not_reported():
    lines = stalled_waits(RECORDS, {"A": "waits for B"}, [], lambda rec: None, NOW)

    assert lines == []


def test_wait_text_matches_target_with_trailing_period():
    lines = stalled_waits(RECORDS, {"A": "waits for B."}, [],
                          lambda rec: (False, NOW - 5 * 3600, NOW - 5 * 3600), NOW)

    assert len(lines) == 1
    assert lines[0].startswith("z: STALLED WAIT on B:")
    assert "A wait for it" in lines[0]


def test_wait_text_matches_hyphenated_target_inside_token():
    records = [RECORDS[0], {"wo": "PK-helper", "zone": "z", "tree": "/trees/PK-helper"}]
    lines = stalled_waits(records, {"A": "waits-PK-helper-promote"}, [],
                          lambda rec: (False, NOW - 5 * 3600, NOW - 5 * 3600), NOW)

    assert len(lines) == 1
    assert lines[0].startswith("z: STALLED WAIT on PK-helper:")
    assert "A wait for it" in lines[0]


def test_wait_text_does_not_match_suffix_parts_as_targets():
    records = [
        {"wo": name, "zone": "z", "tree": f"/trees/{name}"}
        for name in ("A", "PK-helper", "helper", "promote")
    ]
    lines = stalled_waits(records, {"A": "waits-PK-helper-promote"}, [],
                          lambda rec: (False, NOW - 5 * 3600, NOW - 5 * 3600), NOW)

    assert len(lines) == 1
    assert lines[0].startswith("z: STALLED WAIT on PK-helper:")
    assert "STALLED WAIT on helper:" not in lines[0]
    assert "STALLED WAIT on promote:" not in lines[0]


def test_held_reason_does_not_split_unprefixed_hyphenated_token():
    records = [
        {"wo": "A", "zone": "z", "tree": "/trees/A",
         "held": {"because": "waits for the Rust-half set", "at": "2026-01-01T00:00:00+00:00"}},
        {"wo": "Rust", "zone": "z", "tree": "/trees/Rust"},
        {"wo": "half", "zone": "z", "tree": "/trees/half"},
    ]
    lines = stalled_waits(records, {}, [], lambda rec: (False, NOW - 5 * 3600, NOW - 5 * 3600), NOW)

    assert lines == []


def test_target_quiet_three_hours_fifty_nine_minutes_is_not_reported():
    lines = stalled_waits(RECORDS, {"A": "waits for B"}, [],
                          lambda rec: (False, NOW - 3 * 3600 - 59 * 60, NOW - 3 * 3600 - 59 * 60), NOW)

    assert lines == []


def test_target_quiet_four_hours_one_minute_is_reported():
    lines = stalled_waits(RECORDS, {"A": "waits for B"}, [],
                          lambda rec: (False, NOW - 4 * 3600 - 60, NOW - 4 * 3600 - 60), NOW)

    assert len(lines) == 1
    assert lines[0].startswith("z: STALLED WAIT on B:")


def test_set_reports_held_stalled_member_with_ready_members_as_waiters():
    records = [
        {"wo": name, "zone": "z", "tree": f"/trees/{name}",
         "held": {"because": "waits for the Rust-half set", "at": "2026-01-01T00:00:00+00:00"}}
        for name in ("A", "B", "C")
    ]
    times = {
        "A": (False, NOW - 8 * 3600, NOW - 8 * 3600),
        "B": (False, NOW - 7 * 3600, NOW - 7 * 3600),
        "C": (False, NOW - 12 * 3600, NOW - 12 * 3600),
    }

    lines = stalled_waits(records, {}, [(["A", "B", "C"], NOW - 10 * 3600, {"C"})],
                          lambda rec: times[rec["wo"]], NOW)

    assert len(lines) == 1
    assert lines[0].startswith("z: STALLED WAIT on C:")
    assert "A, B wait for it" in lines[0]
    assert "STALLED WAIT on A" not in lines[0]
    assert "STALLED WAIT on B" not in lines[0]


def test_set_member_without_findings_is_not_reported():
    records = [
        {"wo": name, "zone": "z", "tree": f"/trees/{name}"}
        for name in ("A", "B", "C")
    ]
    times = {
        "A": (False, NOW - 12 * 3600, NOW - 12 * 3600),
        "B": (False, NOW - 12 * 3600, NOW - 12 * 3600),
        "C": (False, NOW - 9 * 3600, NOW - 9 * 3600),
    }

    lines = stalled_waits(records, {}, [(["A", "B", "C"], NOW - 10 * 3600, {"C"})],
                          lambda rec: times[rec["wo"]], NOW)

    assert lines == []


def test_held_record_reason_reports_the_target_it_names():
    records = [
        {"wo": "X", "zone": "z", "tree": "/trees/X",
         "held": {"because": "waits for B", "at": "2026-01-01T00:00:00+00:00"}},
        {"wo": "B", "zone": "z", "tree": "/trees/B"},
    ]
    lines = stalled_waits(records, {}, [], lambda rec: (False, NOW - 5 * 3600, NOW - 5 * 3600), NOW)

    assert len(lines) == 1
    assert lines[0].startswith("z: STALLED WAIT on B:")
    assert "X wait for it" in lines[0]


def test_set_owing_member_with_unknown_commit_is_not_stalled():
    records = [{"wo": name, "zone": "z", "tree": f"/trees/{name}"} for name in ("A", "C")]
    times = {"A": (False, NOW - 8 * 3600, NOW - 8 * 3600),
             "C": (False, NOW - 12 * 3600, None)}

    lines = stalled_waits(records, {}, [(["A", "C"], NOW - 10 * 3600, {"A", "C"})],
                          lambda rec: times[rec["wo"]], NOW)

    assert lines == []


def test_live_ready_set_member_can_wait_for_stalled_member():
    records = [{"wo": name, "zone": "z", "tree": f"/trees/{name}"} for name in ("A", "B", "C")]
    times = {"A": (True, NOW - 8 * 3600, NOW - 8 * 3600),
             "B": None,
             "C": (False, NOW - 12 * 3600, NOW - 12 * 3600)}

    lines = stalled_waits(records, {}, [(["A", "B", "C"], NOW - 10 * 3600, {"A", "B", "C"})],
                          lambda rec: times[rec["wo"]], NOW)

    assert len(lines) == 1
    assert lines[0].startswith("z: STALLED WAIT on C:")
    assert "A wait for it" in lines[0]


def test_live_named_target_is_not_stalled_despite_old_activity():
    lines = stalled_waits(RECORDS, {"A": "waits for B"}, [],
                          lambda rec: (True, NOW - 5 * 3600, NOW - 5 * 3600), NOW)

    assert lines == []


def test_named_target_with_unknown_commit_can_be_stalled():
    lines = stalled_waits(RECORDS, {"A": "waits for B"}, [],
                          lambda rec: (False, NOW - 5 * 3600, None), NOW)

    assert len(lines) == 1
    assert lines[0].startswith("z: STALLED WAIT on B:")


def test_commit_time_empty_log_is_unknown():
    with mock.patch("codeteam2.patrol_stalled_waits.subprocess.run", return_value=SimpleNamespace(stdout="")):
        assert _commit_time(Path("/trees/C")) is None


def test_commit_time_git_error_is_unknown():
    with mock.patch("codeteam2.patrol_stalled_waits.subprocess.run", side_effect=OSError("unavailable")):
        assert _commit_time(Path("/trees/C")) is None


def test_patrol_glue_reads_ledger_and_reports_stalled_target():
    t = SimpleNamespace(root=Path("/team"))
    with mock.patch.object(Path, "is_dir", return_value=True), \
            mock.patch.object(Path, "stat", side_effect=FileNotFoundError), \
            mock.patch.object(v1, "landing", return_value=True), \
            mock.patch.object(v1, "lane_ledger_dir", return_value=Path("/ledger")), \
            mock.patch.object(v1, "_someone_inside", return_value=False), \
            mock.patch.object(v1, "_last_activity", return_value=NOW - 5 * 3600), \
            mock.patch.object(patrol, "last_promote", return_value=0.0), \
            mock.patch("codeteam2.patrol_stalled_waits._read_text", return_value="A · waits for B · -\n"), \
            mock.patch("codeteam2.patrol_stalled_waits._review_rows", return_value=[]), \
            mock.patch("codeteam2.patrol_stalled_waits._commit_time", return_value=NOW - 5 * 3600):
        lines = patrol_stalled_waits(t, {"z": {}}, RECORDS, frozenset(), frozenset(), NOW)

    assert len(lines) == 1
    assert lines[0].startswith("z: STALLED WAIT on B:")
    assert "A wait for it" in lines[0]


def _moot_review_lines(partner_state, partner_commit, target_commit=-3600, partner_live=False):
    requested = "2026-11-18T13:21:00-06:00"
    asked = dt.datetime.fromisoformat(requested).timestamp()
    now = asked + 20 * 3600
    records = [
        {"wo": name, "zone": "z", "tree": f"/trees/{name}",
         "held": {"because": "waits for the Rust-half set", "at": requested}}
        for name in ("AriaMcpKit", "mootx01")
    ]
    rows = [
        {"wo": "AriaMcpKit", "state": "findings", "requested": requested,
         "with": [{"wo": "mootx01", "zone": "z", "tip": "x"}]},
        {"wo": "mootx01", "state": partner_state, "requested": requested,
         "with": [{"wo": "AriaMcpKit", "zone": "z", "tip": "x"}]},
    ]
    activity = {Path("/trees/AriaMcpKit"): now - 12 * 3600,
                Path("/trees/mootx01"): now - 11 * 3600}
    commits = {Path("/trees/AriaMcpKit"): None if target_commit is None else asked + target_commit,
               Path("/trees/mootx01"): asked + partner_commit}
    with mock.patch.object(Path, "is_dir", return_value=True), \
            mock.patch.object(Path, "stat", side_effect=FileNotFoundError), \
            mock.patch.object(v1, "landing", return_value=True), \
            mock.patch.object(v1, "lane_ledger_dir", return_value=Path("/ledger")), \
            mock.patch.object(v1, "_someone_inside", side_effect=lambda path: partner_live and path == Path("/trees/mootx01")), \
            mock.patch.object(v1, "_last_activity", side_effect=activity.__getitem__), \
            mock.patch.object(patrol, "last_promote", return_value=0.0), \
            mock.patch("codeteam2.patrol_stalled_waits._read_text", return_value=""), \
            mock.patch("codeteam2.patrol_stalled_waits._review_rows", return_value=rows), \
            mock.patch("codeteam2.patrol_stalled_waits._commit_time", side_effect=commits.__getitem__):
        return patrol_stalled_waits(SimpleNamespace(root=Path("/team")), {"z": {}}, records,
                                    frozenset(), frozenset(), now)


def test_patrol_glue_reports_held_moot_member_owing_rework():
    lines = _moot_review_lines("land", 3600)

    assert len(lines) == 1
    assert lines[0].startswith("z: STALLED WAIT on AriaMcpKit:")
    assert "mootx01 wait for it" in lines[0]


def test_patrol_glue_no_ready_moot_member_means_no_finding():
    assert _moot_review_lines("findings", -3600) == []


def test_patrol_glue_reports_when_owing_partner_has_committed():
    lines = _moot_review_lines("findings", 3600)

    assert len(lines) == 1
    assert lines[0].startswith("z: STALLED WAIT on AriaMcpKit:")
    assert "mootx01 wait for it" in lines[0]


def test_patrol_glue_does_not_report_target_with_unknown_commit():
    assert _moot_review_lines("findings", 3600, target_commit=None) == []


def test_patrol_glue_live_partner_with_commit_is_ready():
    lines = _moot_review_lines("findings", 3600, partner_live=True)

    assert len(lines) == 1
    assert lines[0].startswith("z: STALLED WAIT on AriaMcpKit:")
    assert "mootx01 wait for it" in lines[0]


def _bounced_glue_lines(lab, promoted=0.0):
    t = SimpleNamespace(root=Path("/team"), lab=lab)
    with mock.patch.object(Path, "is_dir", return_value=True), \
            mock.patch.object(Path, "stat", return_value=SimpleNamespace(st_mtime=NOW - 4 * 3600)), \
            mock.patch.object(v1, "landing", return_value=True), \
            mock.patch.object(v1, "lane_ledger_dir", return_value=Path("/ledger")), \
            mock.patch.object(v1, "_someone_inside", return_value=False), \
            mock.patch.object(v1, "_last_activity", return_value=NOW - 5 * 3600), \
            mock.patch.object(patrol, "last_promote", return_value=promoted), \
            mock.patch("codeteam2.patrol_stalled_waits._read_text", return_value="A · waits for B · -\n"), \
            mock.patch("codeteam2.patrol_stalled_waits._review_rows", return_value=[]), \
            mock.patch("codeteam2.patrol_stalled_waits._commit_time", return_value=NOW - 5 * 3600):
        return patrol_stalled_waits(t, {"z": {}}, RECORDS, frozenset(), frozenset(), NOW)


def test_patrol_glue_lab_judges_bounced_target_before_promote():
    lines = _bounced_glue_lines(True)

    assert len(lines) == 1
    assert lines[0].startswith("z: STALLED WAIT on B:")


def test_patrol_glue_non_lab_waits_for_promote_after_bounce():
    assert _bounced_glue_lines(False) == []


def test_patrol_glue_judges_bounced_target_after_promote():
    lines = _bounced_glue_lines(False, promoted=NOW - 3 * 3600)

    assert len(lines) == 1
    assert lines[0].startswith("z: STALLED WAIT on B:")
