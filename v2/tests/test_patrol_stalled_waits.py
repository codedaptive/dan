# codechi:test rit
"""Unit tests for stalled-wait detection's patrol adapter (dan.patrol.patrol_stalled_waits): its glue, commit times
and guards. Its reading of lane ledgers is in test_patrol_stalled_waits_inputs.py."""
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

from dan.patrol import findings as patrol
from dan.patrol.own_work_time import commit_time
from dan.patrol.patrol_stalled_waits import patrol_stalled_waits
from dan.patrol.staged_trees import ledger_rows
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


def test_patrol_reports_bounced_wait_target():
    ports, team = wait_evidence(RECORDS[1:], {"z": "A · waits for B · -"}, NOW, NOW - 5 * 3600,
                                {Path("/trees/B"): NOW - 5 * 3600})
    ports.clock.wall_ns = int((NOW - 4 * 3600) * 1e9)
    ports.files.write_text(team.root / "land/wo/B.bounce.txt", "AGENTS.md")
    lines = patrol_stalled_waits(ports, team, {"z": {}}, RECORDS, frozenset(), NOW, {})

    assert len(lines) == 1
    assert lines[0].startswith("z: STALLED WAIT on B:")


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
    ports, team.t = wait_evidence(RECORDS, {"z": "A · waits for B · -"}, NOW, NOW - 5 * 3600)
    with mock.patch.object(patrol, "work_order_records", return_value=RECORDS):
        lines = patrol.findings(ports, team, {}, {}, store, NOW)

    assert len(lines) == 1
    assert lines[0].startswith("z: STALLED WAIT on B:")
    assert "A wait for it" in lines[0]


def test_findings_logs_stalled_wait_failure(patrol_inputs):
    t = SimpleNamespace(root=Path("/team"), lab=False, m={"land": {"enabled": True}})
    team = SimpleNamespace(t=t, dir=Path("/team/v2"), manifest="fake.toml",
                           team_json=lambda: {"lanes": {}}, halted=lambda: False)
    store = SimpleNamespace(pending=lambda held=True: [])
    logged = []

    ports = patrol_inputs("/team/land/wo")
    with mock.patch("dan.patrol.patrol_stalled_waits.staged_trees", side_effect=RuntimeError("broken")):
        lines = patrol.findings(ports, team, {}, {}, store, NOW, logged.append)

    assert "patrol stalled waits skipped: RuntimeError: broken" in logged
    assert all("STALLED WAIT" not in line for line in lines)


def test_evidence_glue_returns_empty_for_non_landing_team(patrol_inputs):
    ports = patrol_inputs('/team/land/wo')
    team = SimpleNamespace(root=Path("/team"), m={"land": {"enabled": False}})
    with mock.patch("dan.patrol.patrol_stalled_waits.stalled_waits") as check:
        assert patrol_stalled_waits(ports, team, {}, RECORDS, frozenset(), NOW, {}) == []
    check.assert_not_called()


def test_evidence_glue_returns_empty_when_land_wo_missing(patrol_inputs):
    ports = patrol_inputs()
    team = SimpleNamespace(root=Path("/team"), m={"land": {"enabled": True}})
    with mock.patch("dan.patrol.patrol_stalled_waits.stalled_waits") as check:
        assert patrol_stalled_waits(ports, team, {}, RECORDS, frozenset(), NOW, {}) == []
    check.assert_not_called()


def test_evidence_glue_skips_missing_target_tree():
    ports, team = wait_evidence(RECORDS[:1], {"z": "A · waits for B · -"}, NOW, 0)
    assert patrol_stalled_waits(ports, team, {"z": {}}, RECORDS, frozenset(), NOW, {}) == []


def test_guard_unreadable_ledger_yields_empty_text_and_no_line():
    ports, team = wait_evidence(RECORDS, {}, NOW, 0)
    assert ledger_rows(ports.files, Path("/ledger/.ledger.md")) == []
    assert patrol_stalled_waits(ports, team, {"z": {}}, RECORDS, frozenset(), NOW, {}) == []


def test_sweep_missing_tree_does_not_prevent_other_finding():
    records = RECORDS + [{"wo": "D", "zone": "z", "tree": "/trees/D"}]
    ports, team = wait_evidence(records[2:], {"z": "A · waits for B and D · -"}, NOW, NOW - 5 * 3600)
    with mock.patch.object(ports.ledger, "last_activity", wraps=ports.ledger.last_activity) as activity:
        lines = patrol_stalled_waits(ports, team, {"z": {}}, records, frozenset(), NOW, {})
    activity.assert_called_once_with(Path("/trees/D"))

    assert len(lines) == 1
    assert lines[0].startswith("z: STALLED WAIT on D:")
    assert "A wait for it" in lines[0]
