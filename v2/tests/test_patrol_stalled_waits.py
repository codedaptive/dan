"""Unit tests for stalled-wait detection's patrol adapter (codeteam2.patrol_stalled_waits): its glue, commit times
and guards. Its reading of lane ledgers and review sets is in test_patrol_stalled_waits_inputs.py."""
import datetime as dt
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from codeteam2 import patrol  # noqa: E402
from codeteam2.patrol_stalled_waits import _commit_time, _read_text, _review_rows, patrol_stalled_waits  # noqa: E402
from codeteam2.team import v1  # noqa: E402


NOW = 1_000_000.0
RECORDS = [
    {"wo": "A", "zone": "z", "tree": "/trees/A"},
    {"wo": "B", "zone": "z", "tree": "/trees/B"},
]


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
