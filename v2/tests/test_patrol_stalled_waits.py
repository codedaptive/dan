# codechi:test rit
"""Unit tests for stalled-wait detection's patrol adapter (dan.patrol.patrol_stalled_waits): its glue, commit times
and guards. Its reading of lane ledgers and review sets is in test_patrol_stalled_waits_inputs.py."""
import datetime as dt
import json
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

import pytest

from dan.model.process import Result
from dan.patrol import findings as patrol
from dan.patrol.ledger_rows import ledger_rows
from dan.patrol.own_work_time import commit_time
from dan.patrol.patrol_stalled_waits import patrol_stalled_waits
from dan.patrol.review_waits import review_rows
from dan.testing.patrol import wait_evidence
from dan.testing.patrol_records import work_tree

NOW = 1_000_000.0
RECORDS = [
    {"wo": "A", "zone": "z", "tree": "/trees/A"},
    {"wo": "B", "zone": "z", "tree": "/trees/B"},
]


def test_commit_time_empty_log_is_unknown(patrol_inputs):
    ports = patrol_inputs()
    ports.git.init("/trees/C")
    assert commit_time(ports.git, Path("/trees/C")) is None


def test_commit_time_git_error_is_unknown(patrol_inputs):
    assert commit_time(patrol_inputs().git, Path("/trees/C")) is None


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
    ports, team = wait_evidence(records, {}, rows, now, activity, commits)
    if partner_live:
        ports.ledger.occupied.add(Path("/trees/mootx01"))
    return patrol_stalled_waits(ports, team, {"z": {}}, records, frozenset(), frozenset(), now, {})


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


def test_patrol_reports_bounced_wait_target():
    ports, team = wait_evidence(RECORDS[1:], {"z": "A · waits for B · -"}, [], NOW, NOW - 5 * 3600,
                                {Path("/trees/B"): NOW - 5 * 3600})
    ports.clock.wall_ns = int((NOW - 4 * 3600) * 1e9)
    ports.files.write_text(team.root / "land/wo/B.bounce.txt", "AGENTS.md")
    lines = patrol_stalled_waits(ports, team, {"z": {}}, RECORDS, frozenset(), frozenset(), NOW, {})

    assert len(lines) == 1
    assert lines[0].startswith("z: STALLED WAIT on B:")


@pytest.mark.parametrize("landing, expected", [(frozenset(), ["z: STALLED WAIT on B:"]), (None, [])])
def test_patrol_stalled_waits_unknown_landing(landing, expected):
    ports, team = wait_evidence(RECORDS, {"z": "A · waits for B · -"}, [], NOW, NOW - 5 * 3600)
    logged = []
    lines = patrol_stalled_waits(ports, team, {"z": {}}, RECORDS, frozenset(), landing, NOW, {}, log=logged.append)
    assert len(lines) == len(expected)
    assert all(line.startswith(prefix) for line, prefix in zip(lines, expected))
    assert logged == []


def test_findings_unknown_landing_suppresses_stalled_lines():
    ports, t = wait_evidence(RECORDS, {"z": "A · waits for B · -"}, [], NOW, NOW - 5 * 3600)
    for rec in RECORDS:
        base = work_tree(ports, Path(rec["tree"]), int(NOW - 7200), 1)
        ports.files.write_text(t.root / "land/wo" / f'{rec["wo"]}.json', json.dumps({**rec, "base": base}))
    ports.proc.programs["ps"] = lambda inv: (0, Result(1))
    team = SimpleNamespace(t=t, dir=Path("/team/v2"), manifest="fake.toml",
                           team_json=lambda: {"lanes": {"z": {}}}, held=lambda lane: False,
                           halted=lambda: False, update_state=lambda key, fields: None)
    store = SimpleNamespace(pending=lambda held=True: [])
    logged, state = [], {}
    lines = patrol.findings(ports, team, {}, state, store, NOW, logged.append)
    assert all("STALLED WORK ORDER" not in line and "STALLED WAIT" not in line for line in lines)
    assert len(logged) == 1 and "landing list unknown" in logged[0]
    assert state["_patrol"] == {}


def test_evidence_commit_time_parses_valid_log(patrol_inputs):
    ports = patrol_inputs()
    work_tree(ports, Path("/trees/B"), 1700000000)
    with mock.patch.object(ports.git, "tip_time", wraps=ports.git.tip_time) as read:
        assert commit_time(ports.git, Path("/trees/B")) == 1700000000.0
    read.assert_called_once_with("/trees/B")


def test_evidence_findings_includes_real_stalled_wait():
    t = SimpleNamespace(root=Path("/team"), lab=False)
    team = SimpleNamespace(t=t, dir=Path("/team/v2"), manifest="fake.toml",
                           team_json=lambda: {"lanes": {"z": {}}}, held=lambda lane: False,
                           halted=lambda: False)
    store = SimpleNamespace(pending=lambda held=True: [])
    ports, team.t = wait_evidence(RECORDS, {"z": "A · waits for B · -"}, [], NOW, NOW - 5 * 3600)
    with mock.patch.object(patrol, "work_order_records", return_value=RECORDS):
        lines = patrol.findings(ports, team, {}, {}, store, NOW)

    assert len(lines) == 1
    assert lines[0].startswith("z: STALLED WAIT on B:")
    assert "A wait for it" in lines[0]


def test_findings_logs_stalled_wait_failure(patrol_inputs):
    t = SimpleNamespace(root=Path("/team"), lab=False, m={"land": {"enabled": True, "v55": True}})
    team = SimpleNamespace(t=t, dir=Path("/team/v2"), manifest="fake.toml",
                           team_json=lambda: {"lanes": {}}, halted=lambda: False)
    store = SimpleNamespace(pending=lambda held=True: [])
    logged = []

    ports = patrol_inputs("/team/land/wo")
    with mock.patch("dan.patrol.patrol_stalled_waits.review_rows", side_effect=RuntimeError("broken")):
        lines = patrol.findings(ports, team, {}, {}, store, NOW, logged.append)

    assert "patrol stalled waits skipped: RuntimeError: broken" in logged
    assert all("STALLED WAIT" not in line for line in lines)


def test_evidence_glue_returns_empty_for_non_landing_team(patrol_inputs):
    ports = patrol_inputs('/team/land/wo')
    team = SimpleNamespace(root=Path("/team"), m={"land": {"enabled": False}})
    with mock.patch("dan.patrol.patrol_stalled_waits.stalled_waits") as check:
        assert patrol_stalled_waits(ports, team, {}, RECORDS, frozenset(), frozenset(), NOW, {}) == []
    check.assert_not_called()


def test_evidence_glue_returns_empty_when_land_wo_missing(patrol_inputs):
    ports = patrol_inputs()
    team = SimpleNamespace(root=Path("/team"), m={"land": {"enabled": True}})
    with mock.patch("dan.patrol.patrol_stalled_waits.stalled_waits") as check:
        assert patrol_stalled_waits(ports, team, {}, RECORDS, frozenset(), frozenset(), NOW, {}) == []
    check.assert_not_called()


def test_evidence_glue_skips_missing_target_tree():
    ports, team = wait_evidence(RECORDS[:1], {"z": "A · waits for B · -"}, [], NOW, 0)
    assert patrol_stalled_waits(ports, team, {"z": {}}, RECORDS, frozenset(), frozenset(), NOW, {}) == []


def test_guard_glue_swallows_unexpected_review_error():
    ports, team = wait_evidence([], {}, [], NOW, 0)
    logged = []
    with mock.patch("dan.patrol.patrol_stalled_waits._sets", side_effect=RuntimeError("broken")) as sets:
        assert patrol_stalled_waits(ports, team, {}, RECORDS, frozenset(), frozenset(), NOW, {}, log=logged.append) == []
    assert logged == ["patrol stalled waits skipped: RuntimeError: broken"]
    sets.assert_called_once()


def test_guard_review_rows_skips_invalid_json_and_non_dict(patrol_inputs):
    files = [Path("/land/reviews/a-bad.json"), Path("/land/reviews/b-list.json"),
             Path("/land/reviews/c-valid.json")]
    contents = {files[0]: "{bad", files[1]: '[{"wo": "not-a-row"}]',
                files[2]: '{"wo": "B", "state": "findings"}'}
    ports = patrol_inputs("/land/reviews")
    for path, text in contents.items():
        ports.files.write_text(path, text)
    assert [row for _, row in review_rows(ports.files, Path("/land"))] == [{"wo": "B", "state": "findings"}]


def test_guard_review_rows_skips_unreadable_file_and_keeps_other_rows(patrol_inputs):
    files = [Path("/land/reviews/a-unreadable.json"), Path("/land/reviews/b-valid.json"),
             Path("/land/reviews/c-valid.json")]

    ports = patrol_inputs(files[0])
    ports.files.write_text(files[1], '{"wo": "A"}')
    ports.files.write_text(files[2], '{"wo": "B"}')
    assert [row for _, row in review_rows(ports.files, Path("/land"))] == [{"wo": "A"}, {"wo": "B"}]


def test_guard_unreadable_ledger_yields_empty_text_and_no_line():
    ports, team = wait_evidence(RECORDS, {}, [], NOW, 0)
    assert ledger_rows(ports.files, Path("/ledger/.ledger.md")) == []
    assert patrol_stalled_waits(ports, team, {"z": {}}, RECORDS, frozenset(), frozenset(), NOW, {}) == []


def test_sweep_missing_tree_does_not_prevent_other_finding():
    records = RECORDS + [{"wo": "D", "zone": "z", "tree": "/trees/D"}]
    ports, team = wait_evidence(records[2:], {"z": "A · waits for B and D · -"}, [], NOW, NOW - 5 * 3600)
    with mock.patch.object(ports.ledger, "last_activity", wraps=ports.ledger.last_activity) as activity:
        lines = patrol_stalled_waits(ports, team, {"z": {}}, records, frozenset(), frozenset(), NOW, {})
    activity.assert_called_once_with(Path("/trees/D"))

    assert len(lines) == 1
    assert lines[0].startswith("z: STALLED WAIT on D:")
    assert "A wait for it" in lines[0]
