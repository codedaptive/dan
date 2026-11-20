"""Unit tests for stalled-wait detection and its patrol adapter."""
import datetime as dt
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from codeteam2 import patrol  # noqa: E402
from codeteam2.stalled_waits import stalled_waits  # noqa: E402
from codeteam2.patrol_stalled_waits import _commit_time, _read_text, _review_rows, _sets, patrol_stalled_waits  # noqa: E402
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


def test_evidence_commit_time_parses_valid_log():
    def run(args, **kwargs):
        assert args == ["git", "-C", "/trees/B", "log", "-1", "--format=%ct"]
        assert kwargs == {"capture_output": True, "text": True, "timeout": 20}
        return SimpleNamespace(stdout="1700000000\n")

    with mock.patch("codeteam2.patrol_stalled_waits.subprocess.run", side_effect=run):
        assert _commit_time(Path("/trees/B")) == 1700000000.0


def test_evidence_findings_includes_real_stalled_wait():
    t = SimpleNamespace(root=Path("/team"), lab=False)
    team = SimpleNamespace(t=t, dir=Path("/team/v2"), manifest="fake.toml",
                           team_json=lambda: {"lanes": {"z": {}}}, held=lambda lane: False,
                           halted=lambda: False)
    store = SimpleNamespace(pending=lambda held=True: [])
    with mock.patch.object(Path, "is_dir", return_value=True), \
            mock.patch.object(Path, "exists", return_value=False), \
            mock.patch.object(Path, "stat", side_effect=FileNotFoundError), \
            mock.patch.object(v1, "landing", return_value=True), \
            mock.patch.object(v1, "lane_ledger_dir", return_value=Path("/ledger")), \
            mock.patch.object(v1, "_someone_inside", return_value=False), \
            mock.patch.object(v1, "_last_activity", return_value=NOW - 5 * 3600), \
            mock.patch.object(v1, "branch_leftovers", return_value=([], [], [])), \
            mock.patch.object(patrol, "work_order_records", return_value=RECORDS), \
            mock.patch.object(patrol, "running_lands", return_value=set()), \
            mock.patch.object(patrol, "lane_lines", return_value=[]), \
            mock.patch.object(patrol, "stalled_work_orders", return_value=[]), \
            mock.patch.object(patrol, "waiting_reviews", return_value=[]), \
            mock.patch.object(patrol, "team_idle", return_value=None), \
            mock.patch.object(patrol, "patrol_squash_held", return_value=[]), \
            mock.patch("codeteam2.patrol_stalled_waits._read_text", return_value="A · waits for B · -\n"), \
            mock.patch("codeteam2.patrol_stalled_waits._review_rows", return_value=[]), \
            mock.patch("codeteam2.patrol_stalled_waits._commit_time", return_value=NOW - 5 * 3600):
        lines = patrol.findings(team, {}, {}, store, NOW)

    assert len(lines) == 1
    assert lines[0].startswith("z: STALLED WAIT on B:")
    assert "A wait for it" in lines[0]


def test_evidence_live_owing_set_member_is_not_stalled():
    times = {"A": (False, NOW - 8 * 3600, NOW - 8 * 3600),
             "B": (True, NOW - 12 * 3600, NOW - 12 * 3600)}
    lines = stalled_waits(RECORDS, {}, [(["A", "B"], NOW - 10 * 3600, {"A", "B"})],
                          lambda rec: times[rec["wo"]], NOW)

    assert lines == []


@pytest.mark.parametrize("target", [
    {"wo": "B", "zone": "z", "tree": "/trees/B", "held": {"because": "on hold", "at": "2026-01-01"}},
    {"wo": "B", "zone": "z", "tree": "/trees/B", "queued": True},
], ids=["held", "queued"])
def test_evidence_named_target_waiting_itself_is_not_stalled(target):
    lines = stalled_waits([RECORDS[0], target], {"A": "waits for B"}, [],
                          lambda rec: (False, NOW - 5 * 3600, NOW - 5 * 3600), NOW)

    assert lines == []


def test_evidence_ledger_waiter_is_not_named_as_stalled_target():
    lines = stalled_waits(RECORDS, {"A": "waits for B", "B": "waits for elsewhere"}, [],
                          lambda rec: (False, NOW - 5 * 3600, NOW - 5 * 3600), NOW)

    assert lines == []


@pytest.mark.parametrize("name,zone,skip", [
    ("B", "z", frozenset({"B"})),
    ("B", "orc", frozenset()),
    ("docs-x", "z", frozenset()),
    ("revert-x", "z", frozenset()),
], ids=["live-land", "orchestrator", "docs", "revert"])
def test_evidence_skipped_named_target_is_not_reported(name, zone, skip):
    target = {"wo": name, "zone": zone, "tree": "/trees/target"}
    lines = stalled_waits([RECORDS[0], target], {"A": f"waits for {name}"}, [],
                          lambda rec: (False, NOW - 5 * 3600, NOW - 5 * 3600), NOW, skip=skip)

    assert lines == []


@pytest.mark.parametrize("name,zone,skip", [
    ("B", "z", frozenset({"B"})),
    ("B", "orc", frozenset()),
    ("docs-x", "z", frozenset()),
    ("revert-x", "z", frozenset()),
], ids=["live-land", "orchestrator", "docs", "revert"])
def test_evidence_skipped_set_member_is_not_reported(name, zone, skip):
    target = {"wo": name, "zone": zone, "tree": "/trees/target"}
    lines = stalled_waits([RECORDS[0], target], {}, [(["A", name], NOW - 10 * 3600, {name})],
                          lambda rec: (False, NOW - 12 * 3600, NOW - 12 * 3600), NOW, skip=skip)

    assert lines == []


def test_evidence_glue_returns_empty_for_non_landing_team():
    with mock.patch.object(Path, "is_dir", return_value=True), \
            mock.patch.object(v1, "landing", return_value=False), \
            mock.patch("codeteam2.patrol_stalled_waits.stalled_waits") as check:
        assert patrol_stalled_waits(SimpleNamespace(root=Path("/team")), {}, RECORDS,
                                    frozenset(), frozenset(), NOW) == []
    check.assert_not_called()


def test_evidence_glue_returns_empty_when_land_wo_missing():
    with mock.patch.object(Path, "is_dir", return_value=False), \
            mock.patch.object(v1, "landing", return_value=True), \
            mock.patch("codeteam2.patrol_stalled_waits.stalled_waits") as check:
        assert patrol_stalled_waits(SimpleNamespace(root=Path("/team")), {}, RECORDS,
                                    frozenset(), frozenset(), NOW) == []
    check.assert_not_called()


def test_evidence_set_without_ready_open_member_has_no_finding():
    lines = stalled_waits(RECORDS, {}, [(["A", "B", "closed"], NOW - 10 * 3600, {"A", "B"})],
                          lambda rec: (False, NOW - 12 * 3600, NOW - 12 * 3600), NOW)

    assert lines == []


def test_evidence_queued_set_member_is_ready_and_not_stalled():
    records = [{**RECORDS[0], "queued": True}, RECORDS[1]]
    lines = stalled_waits(records, {}, [(["A", "B"], NOW - 10 * 3600, {"A", "B"})],
                          lambda rec: (False, NOW - 12 * 3600, NOW - 12 * 3600), NOW)

    assert len(lines) == 1
    assert lines[0].startswith("z: STALLED WAIT on B:")
    assert "A wait for it" in lines[0]


def test_evidence_quiet_is_called_once_when_target_is_in_two_sets():
    quiet = mock.Mock(return_value=(False, NOW - 12 * 3600, NOW - 12 * 3600))
    lines = stalled_waits(RECORDS, {"A": "waits for B"},
                          [(["A", "B"], NOW - 10 * 3600, {"B"}),
                           (["A", "B"], NOW - 10 * 3600, {"B"})], quiet, NOW)

    assert len(lines) == 1
    assert lines[0].startswith("z: STALLED WAIT on B:")
    quiet.assert_called_once_with(RECORDS[1])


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
        return patrol_stalled_waits(SimpleNamespace(root=Path("/team")), lanes, records, held, frozenset(), NOW)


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


def test_evidence_glue_skips_missing_target_tree():
    def is_dir(path):
        return path != Path("/trees/B")

    with mock.patch.object(Path, "is_dir", is_dir), \
            mock.patch.object(v1, "landing", return_value=True), \
            mock.patch.object(v1, "lane_ledger_dir", return_value=Path("/ledger")), \
            mock.patch("codeteam2.patrol_stalled_waits._read_text", return_value="A · waits for B · -\n"), \
            mock.patch("codeteam2.patrol_stalled_waits._review_rows", return_value=[]):
        assert patrol_stalled_waits(SimpleNamespace(root=Path("/team")), {"z": {}}, RECORDS,
                                    frozenset(), frozenset(), NOW) == []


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


def test_guard_glue_swallows_unexpected_review_error():
    t = SimpleNamespace(root=Path("/team"))
    with mock.patch.object(Path, "is_dir", return_value=True), \
            mock.patch.object(v1, "landing", return_value=True), \
            mock.patch("codeteam2.patrol_stalled_waits._sets", side_effect=RuntimeError("broken")) as sets:
        assert patrol_stalled_waits(t, {}, RECORDS, frozenset(), frozenset(), NOW) == []
    sets.assert_called_once()


def test_guard_review_rows_skips_invalid_json_and_non_dict():
    files = [Path("/land/reviews/a-bad.json"), Path("/land/reviews/b-list.json"),
             Path("/land/reviews/c-valid.json")]
    contents = {files[0]: "{bad", files[1]: '[{"wo": "not-a-row"}]',
                files[2]: '{"wo": "B", "state": "findings"}'}
    with mock.patch.object(Path, "glob", return_value=files), \
            mock.patch.object(Path, "read_text", lambda path: contents[path]):
        assert _review_rows(Path("/land")) == [{"wo": "B", "state": "findings"}]


def test_guard_review_rows_skips_unreadable_file_and_keeps_other_rows():
    files = [Path("/land/reviews/a-unreadable.json"), Path("/land/reviews/b-valid.json"),
             Path("/land/reviews/c-valid.json")]

    def read(path):
        if path == files[0]:
            raise OSError("unreadable")
        return {files[1]: '{"wo": "A"}', files[2]: '{"wo": "B"}'}[path]

    with mock.patch.object(Path, "glob", return_value=files), mock.patch.object(Path, "read_text", read):
        assert _review_rows(Path("/land")) == [{"wo": "A"}, {"wo": "B"}]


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


def test_guard_unreadable_ledger_yields_empty_text_and_no_line():
    with mock.patch.object(Path, "is_dir", return_value=True), \
            mock.patch.object(Path, "glob", return_value=[]), \
            mock.patch.object(Path, "read_text", side_effect=OSError("unreadable")), \
            mock.patch.object(v1, "landing", return_value=True), \
            mock.patch.object(v1, "lane_ledger_dir", return_value=Path("/ledger")):
        assert _read_text(Path("/ledger/.ledger.md")) == ""
        assert patrol_stalled_waits(SimpleNamespace(root=Path("/team")), {"z": {}}, RECORDS,
                                    frozenset(), frozenset(), NOW) == []


def test_sweep_commit_timeout_is_unknown():
    with mock.patch("codeteam2.patrol_stalled_waits.subprocess.run",
                    side_effect=subprocess.TimeoutExpired(cmd="git", timeout=20)):
        assert _commit_time(Path("/trees/B")) is None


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


def test_sweep_missing_tree_does_not_prevent_other_finding():
    records = RECORDS + [{"wo": "D", "zone": "z", "tree": "/trees/D"}]

    def activity(tree):
        if tree == Path("/trees/B"):
            raise RuntimeError("missing tree was read")
        return NOW - 5 * 3600

    with mock.patch.object(Path, "is_dir", lambda path: path != Path("/trees/B")), \
            mock.patch.object(Path, "stat", side_effect=FileNotFoundError), \
            mock.patch.object(v1, "landing", return_value=True), \
            mock.patch.object(v1, "lane_ledger_dir", return_value=Path("/ledger")), \
            mock.patch.object(v1, "_someone_inside", return_value=False), \
            mock.patch.object(v1, "_last_activity", side_effect=activity), \
            mock.patch("codeteam2.patrol_stalled_waits._read_text", return_value="A · waits for B and D · -\n"), \
            mock.patch("codeteam2.patrol_stalled_waits._review_rows", return_value=[]), \
            mock.patch("codeteam2.patrol_stalled_waits._commit_time", return_value=NOW - 5 * 3600):
        lines = patrol_stalled_waits(SimpleNamespace(root=Path("/team")), {"z": {}}, records,
                                    frozenset(), frozenset(), NOW)

    assert len(lines) == 1
    assert lines[0].startswith("z: STALLED WAIT on D:")
    assert "A wait for it" in lines[0]


def test_sweep_capitalized_wait_prefix_names_target():
    lines = stalled_waits(RECORDS, {"A": "Waits-B"}, [],
                          lambda rec: (False, NOW - 5 * 3600, NOW - 5 * 3600), NOW)

    assert len(lines) == 1
    assert lines[0].startswith("z: STALLED WAIT on B:")
    assert "A wait for it" in lines[0]


@pytest.mark.parametrize("prefix", ["blocked", "waiting", "held", "handed", "accepted", "for"])
def test_sweep_wait_word_prefix_names_target(prefix):
    lines = stalled_waits(RECORDS, {"A": f"{prefix}-B"}, [],
                          lambda rec: (False, NOW - 5 * 3600, NOW - 5 * 3600), NOW)

    assert len(lines) == 1
    assert lines[0].startswith("z: STALLED WAIT on B:")
    assert "A wait for it" in lines[0]


def test_sweep_held_record_without_reason_preserves_other_wait():
    records = RECORDS + [{"wo": "X", "zone": "z", "tree": "/trees/X", "held": {"at": "x"}}]
    lines = stalled_waits(records, {"A": "waits for B"}, [],
                          lambda rec: (False, NOW - 5 * 3600, NOW - 5 * 3600), NOW)

    assert len(lines) == 1
    assert lines[0].startswith("z: STALLED WAIT on B:")
    assert "A wait for it" in lines[0]


def test_sweep_owing_set_member_with_recent_activity_is_not_stalled():
    times = {"A": (False, NOW - 8 * 3600, NOW - 8 * 3600),
             "B": (False, NOW - 3600, NOW - 12 * 3600)}
    lines = stalled_waits(RECORDS, {}, [(["A", "B"], NOW - 10 * 3600, {"A", "B"})],
                          lambda rec: times[rec["wo"]], NOW)

    assert lines == []


def test_boundary_commit_at_request_is_not_ready():
    records = [RECORDS[0], {"wo": "C", "zone": "z", "tree": "/trees/C"}]
    times = {"A": (False, NOW - 3600, NOW - 10 * 3600),
             "C": (False, NOW - 12 * 3600, NOW - 12 * 3600)}
    lines = stalled_waits(records, {}, [(["A", "C"], NOW - 10 * 3600, {"A", "C"})],
                          lambda rec: times[rec["wo"]], NOW)

    assert lines == []


def test_boundary_set_member_commit_at_request_and_activity_at_four_hours_is_stalled():
    records = [RECORDS[0], {"wo": "C", "zone": "z", "tree": "/trees/C"}]
    times = {"A": (False, NOW - 8 * 3600, NOW - 8 * 3600),
             "C": (False, NOW - 4 * 3600, NOW - 10 * 3600)}
    lines = stalled_waits(records, {}, [(["A", "C"], NOW - 10 * 3600, {"A", "C"})],
                          lambda rec: times[rec["wo"]], NOW)

    assert len(lines) == 1
    assert lines[0].startswith("z: STALLED WAIT on C:")
    assert "A wait for it" in lines[0]


def test_boundary_named_target_quiet_exactly_four_hours_is_stalled():
    lines = stalled_waits(RECORDS, {"A": "waits for B"}, [],
                          lambda rec: (False, NOW - 4 * 3600, NOW - 4 * 3600), NOW)

    assert len(lines) == 1
    assert lines[0].startswith("z: STALLED WAIT on B:")
    assert "A wait for it" in lines[0]
